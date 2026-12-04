"""
Week lifecycle: create a week, carry over future events, add regular
activities, merge calendar events. One JSON file per ISO week replaces the old
single ``events.json`` + "archive" design, so switching weeks never mixes data.
"""

from __future__ import annotations

import copy
import datetime as dt

from . import repo
from .dates import fmt_range, monday_from_week_id, norm_time, week_id
from .matcher import is_ignored, match_activity
from .repo import SECTION_ELSEWHERE, SECTION_LATER, SECTION_WEEK, norm_event, section_of

NEWSLETTER_CARRY_KEYS = ("mse_enabled", "mse_time", "mse_subevents", "mse_infoboxes")


def monday_of_week(w: dict) -> dt.date:
    return dt.date.fromisoformat(w["monday"])


def previous_week(monday: dt.date) -> dict | None:
    wid = week_id(monday)
    earlier = [x for x in repo.list_weeks() if x < wid]
    return repo.load_week(earlier[-1]) if earlier else None


def event_from_activity(a: dict, day: dt.date) -> dict:
    return norm_event({
        "source": "activity", "activity_id": a["id"],
        "iso_date": day.isoformat(), "time": a["time"], "title": a["title"],
        "title_url": a["title_url"], "place": a["place"], "description": a["description"],
        "links": copy.deepcopy(a["links"]), "hand": a["hand"],
        "flags": activity_flags(a),
    })


def activity_flags(a: dict) -> dict:
    f = dict(a["flags"])
    f["uklid"] = bool(f.get("uklid") and a.get("priority_score", 0) > 0 and a.get("prostory"))
    return f


def add_regular_activities(w: dict, activities: list[dict]) -> int:
    """Add every active ``auto_add`` activity on its weekday unless already present."""
    mon = monday_of_week(w)
    added = 0
    for a in activities:
        if not (a.get("auto_add") and a.get("aktivni", True)) or a.get("weekday") is None:
            continue
        day = (mon + dt.timedelta(days=int(a["weekday"]))).isoformat()
        if any(e["activity_id"] == a["id"] and e["iso_date"] == day for e in w["events"]):
            continue
        w["events"].append(event_from_activity(a, dt.date.fromisoformat(day)))
        added += 1
    return added


def carry_from_previous(w: dict, prev: dict | None = None) -> int:
    """Copy events that are still upcoming (Dále, Od jinud, manual items) from
    the previous week. Same ids are kept, so running it twice adds nothing."""
    monday = monday_of_week(w)
    prev = prev or previous_week(monday)
    if not prev:
        return 0
    have = {e["id"] for e in w["events"]}
    added = 0
    for e in prev["events"]:
        if e["id"] in have or (e["source"] == "activity" and not e["cal_uid"]):
            continue  # regular activities are regenerated, not copied
        if section_of(e, monday) == "past":
            continue
        ne = copy.deepcopy(e)
        ne["order"] = 0
        w["events"].append(ne)
        added += 1
    return added


def create_week(monday: dt.date, settings: dict, activities: list[dict]) -> dict:
    prev = previous_week(monday)
    w = repo.blank_week(monday, settings["newsletter_defaults"])
    if prev:
        for k in NEWSLETTER_CARRY_KEYS:
            w["newsletter"][k] = copy.deepcopy(prev["newsletter"][k])
        carry_from_previous(w, prev)
    add_regular_activities(w, activities)
    return w


def get_or_create_week(wid: str) -> dict:
    w = repo.load_week(wid)
    if w is None:
        monday = monday_from_week_id(wid)
        w = create_week(monday, repo.load_settings(), repo.load_activities_db()["aktivity"])
        repo.save_week(w)
    return w


# ── calendar import ───────────────────────────────────────────────────────────

def import_calendar(w: dict, cal_events: list[dict], activities: list[dict], settings: dict) -> dict:
    """Merge calendar occurrences into the week. Returns counters for the UI."""
    mon = monday_of_week(w)
    week_end = mon + dt.timedelta(days=7)
    ignore_kw = settings["matcher"]["ignore_keywords"]
    by_key = {(e["cal_uid"], e["iso_date"]): e for e in w["events"] if e["cal_uid"]}
    seen = set()
    stats = {"new": 0, "linked": 0, "updated": 0, "missing": 0, "ignored": 0, "unmatched": 0}

    for ce in cal_events:
        day = dt.date.fromisoformat(ce["iso_date"])
        if day < mon:
            continue
        in_week = day < week_end
        key = (ce["uid"], ce["iso_date"])
        ignored = is_ignored(ce["title"], ignore_kw)
        act, _ = (None, 0) if ignored else match_activity(ce["title"], ce["iso_date"], activities)

        # Regular weekly activities only matter in the current week.
        if not in_week and (ignored or (act and act.get("auto_add"))):
            continue
        seen.add(key)

        existing = by_key.get(key)
        if existing:
            existing["cal_missing"] = False
            existing["cal_title"] = ce["title"]
            if ce["time"] and existing.get("cal_time") != ce["time"]:
                # calendar time changed since the last import → follow it
                existing["time"] = ce["time"]
                existing["cal_time"] = ce["time"]
                stats["updated"] += 1
            continue

        if act and in_week:
            # Link to the auto-added event of the same activity on that day.
            twin = next((e for e in w["events"] if e["activity_id"] == act["id"]
                         and e["iso_date"] == ce["iso_date"] and not e["cal_uid"]), None)
            if twin:
                twin.update(cal_uid=ce["uid"], cal_title=ce["title"], cal_time=ce["time"])
                if ce["time"]:
                    twin["time"] = ce["time"]
                by_key[key] = twin
                stats["linked"] += 1
                continue

        if act:
            ev = event_from_activity(act, day)
            if ce["time"]:
                ev["time"] = ce["time"]
            ev["source"] = "calendar"
        else:
            ev = norm_event({
                "source": "calendar", "iso_date": ce["iso_date"], "time": ce["time"],
                "title": ce["title"], "place": ce["place"],
                "flags": {"newsletter": not ignored, "ohlasky": not ignored, "uklid": False},
            })
            stats["unmatched" if not ignored else "ignored"] += 1
        ev.update(cal_uid=ce["uid"], cal_title=ce["title"], cal_time=ce["time"], ignored=ignored)
        if not in_week:
            ev["flags"]["ohlasky"] = False
        w["events"].append(ev)
        by_key[key] = ev
        stats["new"] += 1

    lookahead_end = mon + dt.timedelta(weeks=int(settings["calendar"]["lookahead_weeks"]))
    for e in w["events"]:
        if e["cal_uid"] and (e["cal_uid"], e["iso_date"]) not in seen:
            d = dt.date.fromisoformat(e["iso_date"]) if e["iso_date"] else None
            if d and mon <= d < lookahead_end and not e["cal_missing"]:
                e["cal_missing"] = True
                stats["missing"] += 1
    w["calendar"] = {"imported_at": dt.datetime.now().isoformat(timespec="seconds"), "error": None}
    return stats


def assign_activity(w: dict, ev: dict, activity: dict | None, learn: bool = True) -> None:
    """User says "this calendar event is activity X" → relink, refill and remember."""
    if activity is None:
        ev["activity_id"] = None
        ev["flags"]["uklid"] = False
        return
    day = dt.date.fromisoformat(ev["iso_date"]) if ev["iso_date"] else monday_of_week(w)
    fresh = event_from_activity(activity, day)
    for k in ("activity_id", "title", "title_url", "place", "description", "links", "hand", "flags"):
        ev[k] = fresh[k]
    ev["ignored"] = False
    if learn and ev.get("cal_title"):
        db = repo.load_activities_db()
        for a in db["aktivity"]:
            if a["id"] == activity["id"] and ev["cal_title"] not in a["aliasy"]:
                a["aliasy"].append(ev["cal_title"])
        repo.save_activities_db(db)


# ── ordering / grouping ───────────────────────────────────────────────────────

def _key(e):
    return (e["iso_date"] or "9999-99-99", norm_time(e["time"]), e.get("order", 0))


def grouped(w: dict) -> dict[str, list[dict]]:
    mon = monday_of_week(w)
    out = {SECTION_WEEK: [], SECTION_LATER: [], SECTION_ELSEWHERE: [], "past": []}
    for e in sorted(w["events"], key=_key):
        out[section_of(e, mon)].append(e)
    return out


def same_slot(a: dict, b: dict) -> bool:
    return a["iso_date"] == b["iso_date"] and norm_time(a["time"]) == norm_time(b["time"])


def move_within_slot(w: dict, eid: str, direction: int) -> None:
    """Order is date → time → manual order; arrows only swap events in the same slot."""
    for lst in grouped(w).values():
        ids = [e["id"] for e in lst]
        if eid not in ids:
            continue
        i, j = ids.index(eid), ids.index(eid) + direction
        if 0 <= j < len(lst) and same_slot(lst[i], lst[j]):
            for k, e in enumerate(lst):
                e["order"] = k
            lst[i]["order"], lst[j]["order"] = lst[j]["order"], lst[i]["order"]
        return


def week_label(w: dict) -> str:
    return fmt_range(monday_of_week(w))
