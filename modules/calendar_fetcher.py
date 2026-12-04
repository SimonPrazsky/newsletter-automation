"""
Public Google Calendar (.ics) → list of plain event dicts.

Uses ``icalendar`` + ``recurring-ical-events`` so that weekly repeating events
(RRULE), cancelled occurrences (EXDATE), moved occurrences (RECURRENCE-ID),
folded lines and time zones are all handled correctly. The raw feed is cached
in ``data/calendar_cache.ics`` so the app keeps working offline.
"""

from __future__ import annotations

import datetime as dt
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

from . import storage

TZ = ZoneInfo("Europe/Prague")


class CalendarError(Exception):
    pass


def fetch_ics(url: str, cache_minutes: int = 30, force: bool = False) -> bytes:
    """Return the raw .ics bytes, from cache when fresh enough."""
    cache = storage.CALENDAR_CACHE_FILE
    if not force and cache.exists() and time.time() - cache.stat().st_mtime < cache_minutes * 60:
        return cache.read_bytes()
    if not url:
        raise CalendarError("Není nastavena adresa kalendáře (Nastavení → Obecné).")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "VKH-Hub/2.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
    except urllib.error.HTTPError as e:
        if cache.exists():
            return cache.read_bytes()
        hint = (" Kalendář pravděpodobně není veřejný – v Google Kalendáři použijte "
                "„Tajná adresa ve formátu iCal“ nebo nahrajte .ics soubor ručně.") if e.code == 404 else ""
        raise CalendarError(f"Kalendář vrátil chybu HTTP {e.code}.{hint}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        if cache.exists():
            return cache.read_bytes()
        raise CalendarError(f"Kalendář se nepodařilo stáhnout: {e}") from e
    if b"BEGIN:VCALENDAR" not in data[:2000]:
        raise CalendarError("Adresa nevrací soubor iCal (.ics).")
    storage.write_bytes(cache, data)
    return data


def store_uploaded_ics(data: bytes) -> None:
    if b"BEGIN:VCALENDAR" not in data[:2000]:
        raise CalendarError("Soubor není ve formátu iCal (.ics).")
    storage.write_bytes(storage.CALENDAR_CACHE_FILE, data)


def _text(component, key: str) -> str:
    v = component.get(key)
    return str(v).strip() if v is not None else ""


def parse_events(ics: bytes, start: dt.date, end: dt.date) -> list[dict]:
    """All event occurrences with start date in [start, end)."""
    try:
        cal = icalendar.Calendar.from_ical(ics)
    except ValueError as e:
        raise CalendarError(f"Soubor kalendáře nelze přečíst: {e}") from e
    out = []
    for comp in recurring_ical_events.of(cal, skip_bad_series=True).between(start, end):
        if _text(comp, "STATUS").upper() == "CANCELLED":
            continue
        raw = comp.get("DTSTART").dt
        raw_end = comp.get("DTEND").dt if comp.get("DTEND") else None
        if isinstance(raw, dt.datetime):
            local = raw.astimezone(TZ) if raw.tzinfo else raw
            day, tm = local.date(), f"{local.hour}:{local.minute:02d}"
            end_tm = ""
            if isinstance(raw_end, dt.datetime):
                le = raw_end.astimezone(TZ) if raw_end.tzinfo else raw_end
                end_tm = f"{le.hour}:{le.minute:02d}"
        else:
            day, tm, end_tm = raw, "", ""
        uid = _text(comp, "UID") or f"{_text(comp, 'SUMMARY')}@{day}"
        out.append({
            "uid": uid,
            "title": _text(comp, "SUMMARY"),
            "place": _text(comp, "LOCATION"),
            "description": _text(comp, "DESCRIPTION"),
            "iso_date": day.isoformat(),
            "time": tm,
            "end_time": end_tm,
        })
    out.sort(key=lambda e: (e["iso_date"], e["time"].zfill(5)))
    return out


def load_events(settings: dict, start: dt.date, end: dt.date, force: bool = False) -> list[dict]:
    cal = settings["calendar"]
    return parse_events(fetch_ics(cal["ics_url"], int(cal.get("cache_minutes", 30)), force), start, end)
