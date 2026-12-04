"""Shared page shell and small form helpers."""

from __future__ import annotations

import datetime as dt
import json

from fasthtml.common import (A, Button, Div, Header, Input, Label, Main, Nav, Option, Select, Span,
                             Textarea, Title)
from starlette.responses import Response

from modules import repo
from modules.dates import fmt_range, monday_from_week_id, week_id

TABS = [
    ("planovac", "Plánovač týdne"),
    ("ohlasky", "Ohlášky na mši"),
    ("uklid", "Úklid"),
    ("newsletter", "Newsletter"),
]


def shift_week(wid: str, delta: int) -> str:
    return week_id(monday_from_week_id(wid) + dt.timedelta(weeks=delta))


def week_switcher(tab: str, wid: str):
    mon = monday_from_week_id(wid)
    existing = repo.list_weeks()
    opts = [Option(f"{w} · {fmt_range(monday_from_week_id(w))}", value=f"/{tab}/{w}", selected=(w == wid))
            for w in sorted(set(existing) | {wid}, reverse=True)]
    return Div(
        A("←", href=f"/{tab}/{shift_week(wid, -1)}", cls="iconbtn", title="Předchozí týden"),
        Select(*opts, onchange="location.href=this.value", style="width:auto;max-width:15em",
               title="Uložené týdny", aria_label="Vybrat týden"),
        A("→", href=f"/{tab}/{shift_week(wid, 1)}", cls="iconbtn", title="Další týden"),
        Span(fmt_range(mon), cls="label"),
        cls="weeksw",
    )


def page(title: str, tab: str, wid: str | None, *content):
    tabs = [A(label, href=f"/{key}/{wid}" if wid else f"/{key}", cls="active" if key == tab else "")
            for key, label in TABS]
    tabs.append(A("Nastavení", href="/nastaveni", cls="active" if tab == "nastaveni" else ""))
    return (
        Title(f"{title} · VKH Hub"),
        Header(
            A("VKH Hub", href="/", cls="brand"),
            Nav(*tabs, cls="tabs"),
            week_switcher(tab, wid) if wid and tab != "nastaveni" else Span(style="margin-left:auto"),
            Button("🌓", cls="iconbtn", onclick="toggleTheme()", title="Světlý / tmavý režim",
                   aria_label="Přepnout tmavý režim"),
            cls="topbar",
        ),
        Main(*content),
        Div(id="toast", role="status", aria_live="polite"),
    )


def saved(msg: str = "Uloženo ✓", *events: str, body: str = "", **headers) -> Response:
    """Empty htmx response that shows a toast and fires extra client events."""
    trig = {"toast": msg} if msg else {}
    trig.update({e: True for e in events})
    h = {"HX-Trigger": json.dumps(trig)}
    h.update(headers)
    return Response(body, media_type="text/html", headers=h)


def with_trigger(resp, msg: str | None = None, *events: str):
    """Attach toast/events to an FT response (returns a tuple FastHTML understands)."""
    from fasthtml.common import HttpHeader
    trig = {"toast": msg} if msg else {}
    trig.update({e: True for e in events})
    parts = resp if isinstance(resp, tuple) else (resp,)
    return (*parts, HttpHeader("HX-Trigger", json.dumps(trig)))


# ── form field helpers ────────────────────────────────────────────────────────

AUTOSAVE = {"hx_trigger": "input delay:700ms", "hx_swap": "none"}


def field(label: str, name: str, value="", type="text", hint: str | None = None, **kw):
    inp = (Textarea(value or "", name=name, **kw) if type == "textarea"
           else Input(type=type, name=name, value=value if value is not None else "", **kw))
    parts = [Span(label), inp]
    out = Label(*parts, cls="f")
    return (out, Div(hint, cls="hint")) if hint else out


def check(label: str, name: str, checked: bool, **kw):
    return Label(Input(type="checkbox", name=name, checked=bool(checked), **kw), label, cls="chk")


def select(label: str, name: str, options: list[tuple[str, str]], value, **kw):
    return Label(Span(label),
                 Select(*[Option(t, value=v, selected=(str(v) == str(value))) for v, t in options], name=name, **kw),
                 cls="f")


def lines_to_text(items: list[str]) -> str:
    return "\n".join(items or [])


def text_to_lines(text: str | None) -> list[str]:
    return [x.strip() for x in (text or "").splitlines() if x.strip()]


def csv_to_list(text: str | None) -> list[str]:
    return [x.strip() for x in (text or "").replace("\n", ",").split(",") if x.strip()]


def links_to_text(links: list[dict]) -> str:
    return "\n".join(f"{l['url']} | {l['label']}" if l.get("label") and l["label"] != l["url"] else l["url"]
                     for l in links or [] if l.get("url"))


def text_to_links(text: str | None) -> list[dict]:
    out = []
    for line in text_to_lines(text):
        url, _, label = line.partition("|")
        url, label = url.strip(), label.strip()
        if url:
            out.append({"url": url, "label": label or url, "hand": False})
    return out


def rows_to_text(rows: list[dict], keys: list[str]) -> str:
    return "\n".join(" | ".join(str(r.get(k, "")) for k in keys) for r in rows or [])


def text_to_rows(text: str | None, keys: list[str]) -> list[dict]:
    out = []
    for line in text_to_lines(text):
        parts = [p.strip() for p in line.split("|")]
        parts += [""] * (len(keys) - len(parts))
        # anything beyond the last key stays in the last field
        row = dict(zip(keys[:-1], parts[:len(keys) - 1]))
        row[keys[-1]] = " | ".join(p for p in parts[len(keys) - 1:] if p)
        out.append(row)
    return out
