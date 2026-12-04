"""
Newsletter e-mail HTML (Jinja2 template ``templates/newsletter.html.j2``).

``render(events, cfg)`` takes "flat" events in the original format
(section "V týdnu"/"Dále"/"Od jinud", Czech ``date`` and ``weekday`` strings),
so the output stays identical to the old builder. ``render_week(week)``
converts a week document into that format first.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, Undefined

from .dates import fmt_d, fmt_wd
from .defaults import DEFAULT_WEEK_NEWSLETTER
from .repo import SECTION_ELSEWHERE, SECTION_LATER, SECTION_WEEK
from .weeks import grouped

_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=False,          # descriptions may intentionally contain <a href>
    undefined=Undefined,
    keep_trailing_newline=False,
)


class _Obj(dict):
    """dict with attribute access that returns '' for missing keys (template convenience)."""
    def __getattr__(self, k):
        v = self.get(k, "")
        return v if v is not None else ""


def _wrap(d: dict) -> _Obj:
    o = _Obj(d)
    o["links"] = [_Obj(l) for l in d.get("links") or []]
    return o


def _day_groups(evs: list[dict]) -> list[dict]:
    groups: list[dict] = []
    for e in evs:
        key = (e.get("date", ""), e.get("weekday", ""))
        if not groups or (groups[-1]["date"], groups[-1]["weekday"]) != key:
            groups.append({"date": key[0], "weekday": key[1], "events": []})
        groups[-1]["events"].append(e)
    return groups


def render(events: list[dict], cfg: dict) -> str:
    cfg = {**DEFAULT_WEEK_NEWSLETTER, **cfg}
    evs = [_wrap(e) for e in events]
    week = [e for e in evs if e["section"] == "V týdnu"]
    groups = _day_groups(week)

    mse = None
    if cfg.get("mse_enabled", True):
        mse = {
            "time": cfg.get("mse_time") or "19:00",
            "note": cfg.get("mse_note", ""),
            "subevents": [_Obj(s) for s in cfg.get("mse_subevents") or []],
            "infoboxes": [_Obj(i) for i in cfg.get("mse_infoboxes") or []],
        }

    # Mše goes right after the last Wednesday group; the rest of the week follows.
    wed = max((i for i, g in enumerate(groups) if g["weekday"].strip() == "Středa"), default=-1)
    if mse and wed >= 0:
        col_groups, post_groups = groups[:wed + 1], groups[wed + 1:]
    else:
        col_groups, post_groups = groups, []

    highlight = None
    if cfg.get("highlight_enabled"):
        highlight = {
            "color": cfg.get("highlight_color") or "#a76a65",
            "title": cfg.get("highlight_title", ""),
            "body": cfg.get("highlight_body", ""),
            "link": cfg.get("highlight_link", ""),
            "link_label": cfg.get("highlight_link_label") or "Více informací",
        }

    return _env.get_template("newsletter.html.j2").render(
        date_range=cfg.get("date_range", ""),
        col_groups=col_groups, post_groups=post_groups, mse=mse, highlight=highlight,
        dale_evs=[e for e in evs if e["section"] == "Dále"],
        jinud_evs=[e for e in evs if e["section"] == "Od jinud"],
    )


_SECTION_NAMES = {SECTION_WEEK: "V týdnu", SECTION_LATER: "Dále", SECTION_ELSEWHERE: "Od jinud"}


def flat_events(week: dict) -> list[dict]:
    """Week document → flat newsletter events (only those flagged for the newsletter)."""
    out = []
    for sec, evs in grouped(week).items():
        if sec not in _SECTION_NAMES:
            continue
        for e in evs:
            if not e["flags"].get("newsletter") or e.get("ignored"):
                continue
            d = dt.date.fromisoformat(e["iso_date"]) if e["iso_date"] else None
            date = e["date_text"] or (fmt_d(d) if d else "")
            out.append({
                **e,
                "section": _SECTION_NAMES[sec],
                "date": date,
                "weekday": fmt_wd(d) if (d and sec == SECTION_WEEK) else "",
            })
    return out


def render_week(week: dict) -> str:
    return render(flat_events(week), week["newsletter"])


def filename_slug(text: str) -> str:
    tr = str.maketrans("áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ", "acdeeinorstuuyzACDEEINORSTUUYZ")
    s = text.translate(tr).replace("–", "-").replace("—", "-")
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_") or "newsletter"
