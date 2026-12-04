"""Tab „Plánovač týdne“ – the single place where the week's events are edited."""

from __future__ import annotations

import datetime as dt

from fasthtml.common import (H2, H3, A, Button, Details, Div, Form, Input, Option, P, Select, Small, Span,
                             Summary)
from starlette.exceptions import HTTPException
from starlette.requests import Request

from modules import calendar_fetcher, repo, weeks
from modules.dates import CS_DAYS, default_week, fmt_d, monday_from_week_id, week_id
from modules.repo import SECTION_ELSEWHERE, SECTION_LATER, SECTION_WEEK
from ui.app import rt
from ui.layout import (AUTOSAVE, check, field, links_to_text, page, saved, select, text_to_links,
                       with_trigger)

FLAGS = [("newsletter", "📰", "Do newsletteru"), ("ohlasky", "⛪", "Do ohlášek na mši"),
         ("uklid", "🧹", "Vyžaduje úklid (aktivita se počítá do rozpisu úklidu)")]


def _valid_week(wid: str) -> str:
    if monday_from_week_id(wid) is None:
        raise HTTPException(404, f"Neplatný týden: {wid} (očekávám např. 2026-W49)")
    return wid


# ── components ────────────────────────────────────────────────────────────────

def flag_chip(wid, e, flag):
    _, icon, title = next(f for f in FLAGS if f[0] == flag)
    on = bool(e["flags"].get(flag))
    return Button(icon, cls="chip on" if on else "chip", title=f"{title}: {'ano' if on else 'ne'}",
                  aria_pressed="true" if on else "false",
                  hx_post=f"/api/{wid}/e/{e['id']}/flag/{flag}", hx_swap="outerHTML")


def event_summary(w, e, acts, can_up=False, can_down=False, oob=False):
    wid, eid = w["week"], e["id"]
    act = acts.get(e["activity_id"]) if e["activity_id"] else None
    sub = []
    if e.get("place"):
        sub.append(e["place"])
    if e.get("cal_title") and e["cal_title"] != e["title"]:
        sub.append(f"v kalendáři: „{e['cal_title']}“")
    if e["date_text"]:
        sub.append(f"datum: {e['date_text']}")
    badges = []
    if act:
        badges.append(Span(act["nazev"], cls="badge act", title="Aktivita"))
    elif e["source"] == "calendar" and not e["ignored"]:
        badges.append(Span("❓ neznámá aktivita", cls="badge warn",
                           title="Otevřete a vyberte aktivitu – název se zapamatuje"))
    if e["ignored"]:
        badges.append(Span("ignorováno", cls="badge", title="Název obsahuje ignorované slovo (Nastavení)"))
    if e["cal_missing"]:
        badges.append(Span("⚠ zmizelo z kalendáře", cls="badge warn"))
    if e["source"] == "calendar" or e["cal_uid"]:
        badges.append(Span("📅", cls="badge", title="Z Google kalendáře"))
    when = e["time"] or "—"
    if e["iso_date"] and weeks.section_of(e, weeks.monday_of_week(w)) != SECTION_WEEK:
        d = dt.date.fromisoformat(e["iso_date"])
        when = f"{fmt_d(d)} {e['time']}".strip()
    arrows = Span(
        Button("▲", hx_post=f"/api/{wid}/e/{eid}/move/-1", hx_target="#event-list", title="Posunout výš",
               disabled=not can_up),
        Button("▼", hx_post=f"/api/{wid}/e/{eid}/move/1", hx_target="#event-list", title="Posunout níž",
               disabled=not can_down),
        cls="arrows", onclick="event.preventDefault()") if (can_up or can_down) else ""
    return Summary(
        Span(when, cls="time"),
        Span(e["title"] or "—", Span(" · ".join(sub), cls="sub") if sub else "", cls="title"),
        *badges,
        Span(*[flag_chip(wid, e, f) for f, _, _ in FLAGS], cls="chips", onclick="event.preventDefault()"),
        arrows,
        id=f"sum-{eid}", **({"hx_swap_oob": "true"} if oob else {}),
    )


def event_editor(w, e, acts):
    wid, eid = w["week"], e["id"]
    act_opts = [("", "— žádná —")] + [(a["id"], a["nazev"]) for a in
                                     sorted(acts.values(), key=lambda a: a["nazev"].lower())]
    src = {"manual": "přidáno ručně", "activity": "pravidelná aktivita", "calendar": "Google kalendář"}[e["source"]]
    return Div(
        Form(
            Div(field("Název", "title", e["title"]),
                field("Odkaz na název (volitelné)", "title_url", e["title_url"], placeholder="https://…"),
                cls="grid2"),
            Div(field("Datum", "iso_date", e["iso_date"], type="date"),
                field("Čas", "time", e["time"], placeholder="18:30"),
                field("Místo", "place", e["place"]), cls="grid3"),
            field("Datum textem (volitelné)", "date_text", e["date_text"],
                  hint="Pro „Dále“ bez přesného data, např. „v dubnu“. Přepíše datum v newsletteru."),
            field("Popis", "description", e["description"], type="textarea",
                  hint="Lze použít HTML odkaz: <a href=\"https://…\">text</a>"),
            field("Odkazy", "links", links_to_text(e["links"]), type="textarea",
                  hint="Jeden odkaz na řádek: URL | popisek"),
            Div(select("Styl v newsletteru", "style", [("regular", "Běžný"), ("ticket", "Vstupenka (barevná)")],
                       e["style"]),
                Div(Span("Barva vstupenky", cls="muted", style="font-size:.75rem;font-weight:700;text-transform:uppercase"),
                    Input(type="color", name="ticket_color", value=e["ticket_color"] or "#a76a65")),
                Div(check("🖐 ruka u názvu", "hand", e["hand"]),
                    check("Od jinud (jiná organizace)", "external", e["external"])),
                cls="grid3"),
            select("Aktivita", "activity_id", act_opts, e["activity_id"] or ""),
            P("Změna aktivity doplní název, popis a odkazy z aktivity. Název z kalendáře se zapamatuje, "
              "příště se pozná sám.", cls="hint") if e.get("cal_title") else "",
            hx_post=f"/api/{wid}/e/{eid}", **AUTOSAVE,
        ),
        Div(Button("Smazat událost", cls="btn danger small", hx_delete=f"/api/{wid}/e/{eid}",
                   hx_target="#event-list", hx_confirm=f"Smazat „{e['title']}“?"),
            Small(f" Zdroj: {src}", cls="muted"),
            style="display:flex;align-items:center;gap:10px;justify-content:space-between"),
        cls="body",
    )


def event_row(w, e, acts, can_up=False, can_down=False, open_now=False):
    dim = e["ignored"] or not any(e["flags"].values())
    return Details(event_summary(w, e, acts, can_up, can_down), event_editor(w, e, acts),
                   id=f"ev-{e['id']}", cls="ev dim" if dim else "ev",
                   **({"data_open_now": "1", "open": True} if open_now else {}))


def _rows(w, evs, acts, open_id):
    out = []
    for i, e in enumerate(evs):
        up = i > 0 and weeks.same_slot(evs[i - 1], e)
        down = i + 1 < len(evs) and weeks.same_slot(evs[i + 1], e)
        out.append(event_row(w, e, acts, up, down, e["id"] == open_id))
    return out


def event_list(w, open_id: str | None = None):
    acts = repo.activities_by_id()
    g = weeks.grouped(w)
    mon = weeks.monday_of_week(w)
    parts = [H3("V týdnu", cls="sec-title")]
    for i in range(7):
        day = mon + dt.timedelta(days=i)
        evs = [e for e in g[SECTION_WEEK] if e["iso_date"] == day.isoformat()]
        hidden = [e for e in evs if e["ignored"]]
        shown = [e for e in evs if not e["ignored"]]
        parts.append(Div(f"{CS_DAYS[i]} {fmt_d(day)}", cls="day"))
        parts += _rows(w, shown, acts, open_id) or [Small("—", cls="muted")]
        if hidden:
            parts.append(Details(Summary(Small(f"{len(hidden)} ignorovaných z kalendáře", cls="muted")),
                                 *_rows(w, hidden, acts, open_id)))
    parts.append(H3("Dále", cls="sec-title"))
    parts += _rows(w, g[SECTION_LATER], acts, open_id) or [Small("Nic dalšího naplánováno.", cls="muted")]
    parts.append(H3("Od jinud", cls="sec-title"))
    parts += _rows(w, g[SECTION_ELSEWHERE], acts, open_id) or [Small("—", cls="muted")]
    if g["past"]:
        parts.append(Details(Summary(Small(f"Proběhlé ({len(g['past'])})", cls="muted")),
                             *_rows(w, g["past"], acts, open_id)))
    return tuple(parts)


def calendar_status(w, oob=False):
    c = w.get("calendar") or {}
    kw = {"hx_swap_oob": "true"} if oob else {}
    if c.get("error"):
        return Div(f"Kalendář: {c['error']}", cls="notice err", id="cal-status", **kw)
    if c.get("imported_at"):
        t = c["imported_at"].replace("T", " ")[:16]
        return Div(f"Kalendář naposledy načten {t}. {c.get('summary', '')}", cls="notice ok", id="cal-status", **kw)
    return Div("Kalendář zatím nebyl načten.", cls="notice", id="cal-status", **kw)


# ── pages ─────────────────────────────────────────────────────────────────────

@rt("/")
def get():
    from fasthtml.common import Redirect
    return Redirect(f"/planovac/{week_id(default_week())}")


def _make_redirect(tab: str):
    def get():
        from fasthtml.common import Redirect
        return Redirect(f"/{tab}/{week_id(default_week())}")
    return get


for _tab in ("planovac", "ohlasky", "uklid", "newsletter"):
    rt(f"/{_tab}")(_make_redirect(_tab))


@rt("/planovac/{wid}")
def get(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    acts = repo.load_activities_db()["aktivity"]
    act_opts = [Option(f"{a['nazev']}" + (f" ({CS_DAYS[a['weekday']][:2]})" if a["weekday"] is not None else ""),
                       value=a["id"]) for a in acts if a.get("aktivni", True)]
    return page(
        "Plánovač týdne", "planovac", wid,
        H2("Plánovač týdne"),
        Div(
            Div(
                Button("↻ Načíst z kalendáře", cls="btn", hx_post=f"/api/{wid}/calendar/import",
                       hx_target="#event-list", hx_swap="innerHTML"),
                Form(Input(type="file", name="ics", accept=".ics,text/calendar", required=True,
                           style="width:auto;max-width:14em"),
                     Button("Nahrát .ics", cls="btn secondary"),
                     hx_post=f"/api/{wid}/calendar/upload", hx_encoding="multipart/form-data",
                     hx_target="#event-list", hx_swap="innerHTML", style="display:flex;gap:6px"),
                Button("⤵ Doplnit pravidelné akce", cls="btn secondary", hx_post=f"/api/{wid}/refill",
                       hx_target="#event-list", hx_swap="innerHTML",
                       title="Přidá chybějící pravidelné aktivity a budoucí akce z minulého týdne"),
                cls="toolbar"),
            Div(
                Button("+ Nová událost", cls="btn secondary", hx_post=f"/api/{wid}/e/new",
                       hx_target="#event-list", hx_swap="innerHTML"),
                Form(Select(Option("+ přidat aktivitu…", value=""), *act_opts, name="activity_id",
                            style="width:auto"),
                     hx_post=f"/api/{wid}/e/new", hx_trigger="change", hx_target="#event-list",
                     hx_swap="innerHTML", **{"hx-on::after-request": "this.reset()"}),
                Span("📰 newsletter · ⛪ ohlášky · 🧹 úklid – kliknutím zapnete/vypnete. "
                     "Úpravy se ukládají samy.", cls="muted", style="font-size:.85rem"),
                cls="toolbar"),
            calendar_status(w),
            cls="card"),
        Div(*event_list(w), id="event-list", hx_get=f"/api/{wid}/list", hx_trigger="listChanged from:body",
            hx_swap="innerHTML"),
    )


# ── API ───────────────────────────────────────────────────────────────────────

@rt("/api/{wid}/list")
def get(wid: str):
    return event_list(weeks.get_or_create_week(_valid_week(wid)))


def _import(w, events_or_error):
    if isinstance(events_or_error, Exception):
        w["calendar"] = {**(w.get("calendar") or {}), "error": str(events_or_error)}
        repo.save_week(w)
        return with_trigger((*event_list(w), calendar_status(w, oob=True)), "Kalendář se nepodařilo načíst")
    db = repo.load_activities_db()
    stats = weeks.import_calendar(w, events_or_error, db["aktivity"], repo.load_settings())
    parts = [f"nové: {stats['new']}", f"propojené: {stats['linked']}"]
    if stats["unmatched"]:
        parts.append(f"nerozpoznané: {stats['unmatched']}")
    if stats["missing"]:
        parts.append(f"zmizelé: {stats['missing']}")
    if stats["updated"]:
        parts.append(f"změněný čas: {stats['updated']}")
    w["calendar"]["summary"] = ", ".join(parts) + "."
    repo.save_week(w)
    return with_trigger((*event_list(w), calendar_status(w, oob=True)), "Kalendář načten ✓",
                        "ohlaskyChanged", "previewChanged")


def _cal_range(w, settings):
    mon = weeks.monday_of_week(w)
    return mon, mon + dt.timedelta(weeks=int(settings["calendar"]["lookahead_weeks"]))


@rt("/api/{wid}/calendar/import")
def post(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    s = repo.load_settings()
    try:
        evs = calendar_fetcher.load_events(s, *_cal_range(w, s), force=True)
    except calendar_fetcher.CalendarError as e:
        evs = e
    return _import(w, evs)


@rt("/api/{wid}/calendar/upload")
async def post(wid: str, req: Request):
    w = weeks.get_or_create_week(_valid_week(wid))
    form = await req.form()
    up = form.get("ics")
    s = repo.load_settings()
    try:
        data = await up.read() if up is not None and hasattr(up, "read") else b""
        calendar_fetcher.store_uploaded_ics(data)
        evs = calendar_fetcher.parse_events(data, *_cal_range(w, s))
    except calendar_fetcher.CalendarError as e:
        evs = e
    return _import(w, evs)


@rt("/api/{wid}/refill")
def post(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    n = weeks.add_regular_activities(w, repo.load_activities_db()["aktivity"]) + weeks.carry_from_previous(w)
    repo.save_week(w)
    return with_trigger(event_list(w), f"Doplněno: {n}", "ohlaskyChanged", "previewChanged")


@rt("/api/{wid}/e/new")
async def post(wid: str, req: Request):
    w = weeks.get_or_create_week(_valid_week(wid))
    form = await req.form()
    aid = form.get("activity_id") or ""
    mon = weeks.monday_of_week(w)
    acts = repo.activities_by_id()
    if aid and aid in acts:
        a = acts[aid]
        day = mon + dt.timedelta(days=a["weekday"] if a["weekday"] is not None else 0)
        ev = weeks.event_from_activity(a, day)
    elif aid:
        return saved("Aktivita nenalezena")
    else:
        ev = repo.norm_event({"iso_date": mon.isoformat()})
    w["events"].append(ev)
    repo.save_week(w)
    return with_trigger(event_list(w, open_id=ev["id"]), "Přidáno ✓", "ohlaskyChanged", "previewChanged")


@rt("/api/{wid}/e/{eid}")
async def post(wid: str, eid: str, req: Request):
    w = weeks.get_or_create_week(_valid_week(wid))
    e = repo.find_event(w, eid)
    if not e:
        return saved("Událost už neexistuje – obnovte stránku")
    f = await req.form()
    before = (e["iso_date"], e["external"], e["date_text"], e["activity_id"])
    e.update(
        title=f.get("title", "").strip(), title_url=f.get("title_url", "").strip(),
        iso_date=f.get("iso_date", ""), time=f.get("time", "").strip(), place=f.get("place", "").strip(),
        date_text=f.get("date_text", "").strip(), description=f.get("description", ""),
        links=text_to_links(f.get("links")), style=f.get("style", "regular"),
        ticket_color=f.get("ticket_color", "#a76a65"), hand=f.get("hand") == "on",
        external=f.get("external") == "on",
    )
    new_aid = f.get("activity_id") or None
    if new_aid != e["activity_id"]:
        weeks.assign_activity(w, e, repo.activities_by_id().get(new_aid) if new_aid else None)
    repo.save_week(w)
    after = (e["iso_date"], e["external"], e["date_text"], e["activity_id"])
    if before != after:   # moved to another day/section or refilled → redraw the list
        return saved("Uloženo ✓", "listChanged", "ohlaskyChanged", "previewChanged")
    acts = repo.activities_by_id()
    return with_trigger(event_summary(w, e, acts, oob=True), "Uloženo ✓", "ohlaskyChanged", "previewChanged")


@rt("/api/{wid}/e/{eid}")
def delete(wid: str, eid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    w["events"] = [e for e in w["events"] if e["id"] != eid]
    repo.save_week(w)
    return with_trigger(event_list(w), "Smazáno", "ohlaskyChanged", "previewChanged")


@rt("/api/{wid}/e/{eid}/flag/{flag}")
def post(wid: str, eid: str, flag: str):
    if flag not in {f for f, _, _ in FLAGS}:
        return saved("Neznámý příznak")
    w = weeks.get_or_create_week(_valid_week(wid))
    e = repo.find_event(w, eid)
    if not e:
        return saved("Událost už neexistuje – obnovte stránku")
    e["flags"][flag] = not e["flags"].get(flag)
    repo.save_week(w)
    return with_trigger(flag_chip(wid, e, flag), None, "ohlaskyChanged", "previewChanged")


@rt("/api/{wid}/e/{eid}/move/{direction}")
def post(wid: str, eid: str, direction: int):
    w = weeks.get_or_create_week(_valid_week(wid))
    weeks.move_within_slot(w, eid, 1 if int(direction) > 0 else -1)
    repo.save_week(w)
    return with_trigger(event_list(w), None, "previewChanged")
