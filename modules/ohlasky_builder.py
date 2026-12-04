"""Ohlášky na mši – plain text (works in WhatsApp too: *bold*)."""

from __future__ import annotations

import datetime as dt

from .dates import fmt_d, fmt_range, fmt_wd
from .repo import SECTION_LATER, SECTION_WEEK
from .weeks import grouped


def collect(week: dict) -> tuple[list[dict], list[dict]]:
    g = grouped(week)
    pick = lambda evs: [e for e in evs if e["flags"].get("ohlasky") and not e.get("ignored")]
    return pick(g[SECTION_WEEK]), pick(g[SECTION_LATER])


def _line(e: dict, with_weekday: bool) -> str:
    d = dt.date.fromisoformat(e["iso_date"]) if e["iso_date"] else None
    when = []
    if d:
        when.append(f"{fmt_wd(d)} {fmt_d(d)}" if with_weekday else fmt_d(d))
    elif e.get("date_text"):
        when.append(e["date_text"])
    if e.get("time"):
        when.append(e["time"])
    head = " ".join(when)
    place = f" ({e['place']})" if e.get("place") else ""
    return f"• {head + ' – ' if head else ''}*{e['title']}*{place}"


def build_text(week: dict, settings: dict) -> str:
    cfg = settings["ohlasky"]
    mon = dt.date.fromisoformat(week["monday"])
    this_week, later = collect(week)
    out = [f"📋 *{cfg.get('nadpis') or 'OHLÁŠKY'} – {fmt_range(mon)}*", ""]
    if cfg.get("pravidelne"):
        out.append("⛪ *Pravidelně:*")
        out += [f"• {x}" for x in cfg["pravidelne"] if x.strip()]
        out.append("")
    if this_week:
        out.append("📅 *Program na tento týden:*")
        out += [_line(e, True) for e in this_week]
        out.append("")
    if later:
        out.append("🔭 *Dále:*")
        out += [_line(e, False) for e in later]
        out.append("")
    adhoc = [x for x in week["ohlasky"].get("adhoc", []) if x.strip()]
    if adhoc:
        out.append("📢 *Mimořádná oznámení:*")
        out += [f"• {x}" for x in adhoc]
        out.append("")
    if week["ohlasky"].get("poznamka"):
        out += [week["ohlasky"]["poznamka"], ""]
    if cfg.get("zaver"):
        out.append(cfg["zaver"])
    return "\n".join(out).strip()
