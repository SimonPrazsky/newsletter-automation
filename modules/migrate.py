"""
One-off migration from the old Newsletter Builder files in the repo root
(``akce.json``, ``events.json``, ``config.json``, ``archive.json``) into
``data/``. Runs automatically on the first start when ``data/`` has no
activities yet. The old files are left untouched.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
from pathlib import Path

from . import repo, storage
from .dates import monday_of, week_id
from .defaults import DEFAULT_ACTIVITIES, DEFAULT_WEEK_NEWSLETTER
from .matcher import match_activity, normalize


def _read(p: Path):
    return json.loads(p.read_text("utf-8")) if p.exists() else None


def _migrate_links(obj: dict) -> list:
    if "links" in obj:
        return obj["links"] or []
    url = obj.get("link", "")
    return [{"url": url, "label": obj.get("link_label") or url, "hand": False}] if url else []


def _old_event_to_new(e: dict, monday: dt.date, activities: list[dict]) -> dict:
    sec = e.get("section", "V týdnu")
    iso = e.get("iso_date", "")
    date_text = ""
    if sec != "V týdnu" and not iso:
        date_text = e.get("date", "")
        raw = date_text.strip().rstrip(".").split(".")
        try:  # "4.4." → nearest future date from the newsletter week
            d = dt.date(monday.year, int(raw[1]), int(raw[0]))
            if d < monday - dt.timedelta(days=60):
                d = d.replace(year=d.year + 1)
            iso, date_text = d.isoformat(), ""
        except (ValueError, IndexError):
            pass
    act, score = match_activity(e.get("title", ""), iso or monday.isoformat(), activities)
    ev = {
        "id": e.get("id"), "source": "manual", "external": sec == "Od jinud",
        "iso_date": iso, "date_text": date_text,
        "time": e.get("time", ""), "title": e.get("title", ""), "title_url": e.get("title_url", ""),
        "place": e.get("place", ""), "description": e.get("description", ""),
        "links": _migrate_links(e), "style": e.get("style", "regular"),
        "ticket_color": e.get("ticket_color", "#a76a65"), "hand": e.get("hand", False),
        "flags": {"newsletter": True, "ohlasky": sec == "V týdnu", "uklid": False},
    }
    if act and score >= 3:
        ev["activity_id"] = act["id"]
        ev["source"] = "activity"
        ev["flags"]["uklid"] = bool(act["flags"]["uklid"] and act["priority_score"] > 0)
    return repo.norm_event(ev)


def _week_from_old(events: list, cfg: dict, activities: list[dict]) -> dict | None:
    try:
        monday = monday_of(dt.date.fromisoformat(cfg.get("week_monday", "")))
    except ValueError:
        return None
    w = repo.blank_week(monday)
    w["newsletter"] = {**copy.deepcopy(DEFAULT_WEEK_NEWSLETTER),
                       **{k: v for k, v in cfg.items() if k in DEFAULT_WEEK_NEWSLETTER}}
    w["events"] = [_old_event_to_new(e, monday, activities) for e in events]
    return w


def merge_akce(activities: list[dict], akce: list[dict]) -> list[dict]:
    """Copy newsletter texts from the old akce library onto matching activities."""
    for ak in akce:
        wd = ak.get("weekday", 0)
        fake_date = (dt.date(2026, 1, 5) + dt.timedelta(days=wd)).isoformat()  # a Monday + wd
        act, score = match_activity(ak.get("title", ""), fake_date, activities)
        if not act or score < 3:
            act = copy.deepcopy(repo.ACTIVITY_DEFAULTS)
            act.update(id=normalize(ak.get("title", "akce")).replace(" ", "_")[:30] or repo.new_id(),
                       nazev=ak.get("title", ""), keywords=[ak.get("title", "")],
                       flags={"newsletter": True, "ohlasky": True, "uklid": False})
            activities.append(act)
        act.update(title=ak.get("title", act["title"]), weekday=wd, time=ak.get("time", ""),
                   place=ak.get("place", ""), description=ak.get("description", ""),
                   links=_migrate_links(ak), title_url=ak.get("title_url", ""),
                   hand=ak.get("hand", False), auto_add=bool(ak.get("auto_add")))
    return activities


def run(root: Path | None = None) -> list[str]:
    """Returns a list of human-readable log lines."""
    root = root or storage.BASE_DIR
    log = []
    if storage.ACTIVITIES_FILE.exists():
        return log
    db = copy.deepcopy(DEFAULT_ACTIVITIES)
    akce = _read(root / "akce.json")
    if akce:
        merge_akce(db["aktivity"], akce)
        log.append(f"Převedeno {len(akce)} akcí z akce.json do aktivit.")
    db["aktivity"] = [repo._norm_activity(a) for a in db["aktivity"]]
    repo.save_activities_db(db)
    acts = db["aktivity"]

    cfg, events = _read(root / "config.json"), _read(root / "events.json")
    if cfg:
        s = repo.load_settings()
        for k in ("mse_subevents", "mse_infoboxes", "mse_time", "mse_enabled"):
            if k in cfg:
                s["newsletter_defaults"][k] = cfg[k]
        repo.save_settings(s)
    for item in _read(root / "archive.json") or []:
        w = _week_from_old(item.get("events", []), item.get("config", {}), acts)
        if w and not repo.week_exists(w["week"]):
            repo.save_week(w)
            log.append(f"Archiv → týden {w['week']}.")
    if cfg and events is not None:
        w = _week_from_old(events, cfg, acts)
        if w:
            repo.save_week(w)
            log.append(f"Rozpracovaný newsletter → týden {w['week']} ({len(w['events'])} událostí).")
    return log
