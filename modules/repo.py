"""
Typed-ish accessors on top of ``storage``: settings, activities, cleaning
rules/history and per-week documents. Everything is a plain dict so the JSON
files stay readable and hand-editable.
"""

from __future__ import annotations

import copy
import datetime as dt
import uuid

from . import storage
from .dates import fmt_range, monday_from_week_id, week_id
from .defaults import (DEFAULT_ACTIVITIES, DEFAULT_CLEANING_HISTORY, DEFAULT_CLEANING_RULES,
                       DEFAULT_SETTINGS, DEFAULT_WEEK_NEWSLETTER)

SECTION_WEEK, SECTION_LATER, SECTION_ELSEWHERE = "tyden", "dale", "jinde"


def new_id() -> str:
    return uuid.uuid4().hex[:12]


# ── settings ──────────────────────────────────────────────────────────────────

def load_settings() -> dict:
    return storage.deep_merge(DEFAULT_SETTINGS, storage.read_json(storage.SETTINGS_FILE, {}))


def save_settings(s: dict) -> None:
    storage.write_json(storage.SETTINGS_FILE, s)


# ── activities ────────────────────────────────────────────────────────────────

ACTIVITY_DEFAULTS = {
    "nazev": "Nová aktivita", "title": "", "keywords": [], "aliasy": [], "weekday": None,
    "time": "", "place": "", "description": "", "links": [], "title_url": "", "hand": False,
    "auto_add": False, "flags": {"newsletter": True, "ohlasky": True, "uklid": True},
    "org": [], "priority_score": 0, "prostory": [], "aktivni": True,
}


def _norm_activity(a: dict) -> dict:
    out = storage.deep_merge(ACTIVITY_DEFAULTS, a)
    out["id"] = a.get("id") or new_id()
    if isinstance(out["org"], str):  # spec allowed a single name
        out["org"] = [p.strip() for p in out["org"].split(",") if p.strip()]
    out["title"] = out["title"] or out["nazev"]
    return out


def load_activities_db() -> dict:
    raw = storage.read_json(storage.ACTIVITIES_FILE, DEFAULT_ACTIVITIES)
    raw.setdefault("drobne_ukoly_stalci", [])
    raw["aktivity"] = [_norm_activity(a) for a in raw.get("aktivity", [])]
    return raw


def save_activities_db(db: dict) -> None:
    db["aktivity"].sort(key=lambda a: (a["weekday"] if a["weekday"] is not None else 9, a["nazev"].lower()))
    storage.write_json(storage.ACTIVITIES_FILE, db)


def activities_by_id() -> dict[str, dict]:
    return {a["id"]: a for a in load_activities_db()["aktivity"]}


# ── cleaning ──────────────────────────────────────────────────────────────────

def load_cleaning_rules() -> dict:
    data = storage.read_json(storage.CLEANING_RULES_FILE, {})
    # Top-level keys from the file win completely (so deleting a space or task
    # sticks); only the small option dicts get missing keys filled in.
    out = {**copy.deepcopy(DEFAULT_CLEANING_RULES), **data}
    for k in ("algoritmus", "zprava"):
        out[k] = storage.deep_merge(DEFAULT_CLEANING_RULES[k], data.get(k, {}))
    return out


def save_cleaning_rules(r: dict) -> None:
    storage.write_json(storage.CLEANING_RULES_FILE, r)


def load_cleaning_history() -> dict:
    h = storage.read_json(storage.CLEANING_HISTORY_FILE, DEFAULT_CLEANING_HISTORY)
    h.setdefault("prirazeni", [])
    return h


def save_cleaning_history(h: dict) -> None:
    h["prirazeni"].sort(key=lambda x: (x["week"], x["task"]))
    storage.write_json(storage.CLEANING_HISTORY_FILE, h)


# ── events & weeks ────────────────────────────────────────────────────────────

EVENT_DEFAULTS = {
    "source": "manual",        # manual | activity | calendar
    "activity_id": None,
    "cal_uid": None,
    "cal_missing": False,      # was in the calendar, disappeared on re-import
    "ignored": False,          # matched an ignore keyword
    "external": False,         # "Od jinud" section
    "iso_date": "",
    "date_text": "",           # free-text date for "Dále" (e.g. "duben")
    "time": "", "title": "Nová událost", "title_url": "", "place": "", "description": "",
    "links": [], "style": "regular", "ticket_color": "#a76a65", "hand": False,
    "order": 0,
    "flags": {"newsletter": True, "ohlasky": True, "uklid": False},
}


def norm_event(e: dict) -> dict:
    out = storage.deep_merge(EVENT_DEFAULTS, e)
    out["id"] = e.get("id") or new_id()
    return out


def section_of(ev: dict, monday: dt.date) -> str:
    if ev.get("external"):
        return SECTION_ELSEWHERE
    try:
        d = dt.date.fromisoformat(ev.get("iso_date") or "")
    except ValueError:
        return SECTION_LATER
    if monday <= d <= monday + dt.timedelta(days=6):
        return SECTION_WEEK
    return SECTION_LATER if d > monday else "past"


def week_path(wid: str):
    return storage.WEEKS_DIR / f"{wid}.json"


def week_exists(wid: str) -> bool:
    return week_path(wid).exists()


def list_weeks() -> list[str]:
    if not storage.WEEKS_DIR.exists():
        return []
    return sorted(p.stem for p in storage.WEEKS_DIR.glob("*-W*.json"))


def blank_week(monday: dt.date, newsletter_defaults: dict | None = None) -> dict:
    nl = copy.deepcopy(newsletter_defaults or DEFAULT_WEEK_NEWSLETTER)
    nl["date_range"] = fmt_range(monday)
    nl["highlight_enabled"] = False
    nl["mse_note"] = ""
    return {
        "week": week_id(monday),
        "monday": monday.isoformat(),
        "events": [],
        "newsletter": nl,
        "ohlasky": {"adhoc": [], "poznamka": ""},
        "uklid": {"overrides": {}, "confirmed": False},
        "calendar": {"imported_at": None, "error": None},
    }


def load_week(wid: str) -> dict | None:
    p = week_path(wid)
    if not p.exists():
        return None
    w = storage.read_json(p, {})
    mon = monday_from_week_id(wid)
    base = blank_week(mon)
    base["newsletter"] = {}  # don't overwrite saved newsletter fields with blanks
    w = storage.deep_merge(base, w)
    w["newsletter"] = storage.deep_merge(DEFAULT_WEEK_NEWSLETTER, w.get("newsletter", {}))
    w["events"] = [norm_event(e) for e in w.get("events", [])]
    return w


def save_week(w: dict) -> None:
    storage.write_json(week_path(w["week"]), w)


def find_event(w: dict, eid: str) -> dict | None:
    return next((e for e in w["events"] if e["id"] == eid), None)
