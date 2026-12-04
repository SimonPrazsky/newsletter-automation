"""Czech date helpers and ISO-week handling."""

from __future__ import annotations

import datetime as dt

CS_DAYS = ["Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek", "Sobota", "Neděle"]
CS_DAYS_SHORT = ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"]
CS_MONTHS = ["ledna", "února", "března", "dubna", "května", "června",
             "července", "srpna", "září", "října", "listopadu", "prosince"]


def today() -> dt.date:
    return dt.date.today()


def monday_of(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def week_id(monday: dt.date) -> str:
    """ISO week id, e.g. ``2026-W49``."""
    y, w, _ = monday.isocalendar()
    return f"{y}-W{w:02d}"


def monday_from_week_id(wid: str) -> dt.date | None:
    try:
        y, w = wid.split("-W")
        return dt.date.fromisocalendar(int(y), int(w), 1)
    except (ValueError, AttributeError):
        return None


def default_week() -> dt.date:
    """The week we're usually preparing: next week from Thursday on, else this week."""
    t = today()
    mon = monday_of(t)
    return mon + dt.timedelta(days=7) if t.weekday() >= 3 else mon


def parse_iso(s: str | None) -> dt.date | None:
    if not s:
        return None
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def fmt_d(d: dt.date) -> str:
    return f"{d.day}.{d.month}."


def fmt_wd(d: dt.date) -> str:
    return CS_DAYS[d.weekday()]


def fmt_range(mon: dt.date) -> str:
    sun = mon + dt.timedelta(6)
    if mon.month == sun.month:
        return f"{mon.day}.–{sun.day}. {CS_MONTHS[sun.month - 1]} {sun.year}"
    if mon.year == sun.year:
        return f"{mon.day}. {CS_MONTHS[mon.month - 1]} – {sun.day}. {CS_MONTHS[sun.month - 1]} {sun.year}"
    return (f"{mon.day}. {CS_MONTHS[mon.month - 1]} {mon.year} – "
            f"{sun.day}. {CS_MONTHS[sun.month - 1]} {sun.year}")


def norm_time(t: str | None) -> str:
    """'7:00' -> '07:00' for sorting; empty times sort last."""
    t = (t or "").strip()
    if not t:
        return "99:99"
    head = t.split("–")[0].split("-")[0].strip()
    if ":" in head and len(head.split(":")[0]) == 1:
        head = "0" + head
    return head


def weeks_between(a: dt.date, b: dt.date) -> int:
    """Whole weeks from a to b (b later)."""
    return (monday_of(b) - monday_of(a)).days // 7
