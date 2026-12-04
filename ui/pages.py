"""Tabs Newsletter, Ohlášky na mši and Úklid."""

from __future__ import annotations

import datetime as dt

from fasthtml.common import (H2, H3, A, Button, Details, Div, Form, Iframe, Li, Option, P, Pre, Select, Small,
                             Span, Summary, Table, Tbody, Td, Th, Thead, Tr, Ul)
from starlette.requests import Request
from starlette.responses import HTMLResponse, Response

from modules import cleaning_engine, newsletter, ohlasky_builder, repo, weeks
from modules.dates import fmt_d, fmt_range
from modules.repo import SECTION_ELSEWHERE, SECTION_LATER, SECTION_WEEK
from ui.app import rt
from ui.layout import (AUTOSAVE, check, field, lines_to_text, page, rows_to_text, saved, text_to_lines,
                       text_to_rows, with_trigger)
from ui.planner import _valid_week, flag_chip

SUBEVENT_KEYS = ["label", "time", "detail"]
INFOBOX_KEYS = ["title", "body"]


# ══ Newsletter ════════════════════════════════════════════════════════════════

@rt("/newsletter/{wid}")
def get(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    nl = w["newsletter"]
    g = weeks.grouped(w)
    count = lambda sec: sum(1 for e in g[sec] if e["flags"]["newsletter"] and not e["ignored"])
    form = Form(
        H3("Nastavení tohoto vydání"),
        field("Rozsah dat v záhlaví", "date_range", nl["date_range"],
              hint=f"Prázdné = automaticky („{fmt_range(weeks.monday_of_week(w))}“)."),
        Details(Summary("Zvýrazněný box"),
                check("Zobrazit box", "highlight_enabled", nl["highlight_enabled"]),
                field("Nadpis", "highlight_title", nl["highlight_title"]),
                field("Text", "highlight_body", nl["highlight_body"], type="textarea"),
                Div(field("Odkaz (URL)", "highlight_link", nl["highlight_link"]),
                    field("Popisek odkazu", "highlight_link_label", nl["highlight_link_label"]), cls="grid2"),
                field("Barva", "highlight_color", nl["highlight_color"], type="color"),
                cls="box", open=nl["highlight_enabled"]),
        Details(Summary("Studentská mše svatá"),
                check("Zobrazit sekci", "mse_enabled", nl["mse_enabled"]),
                field("Čas mše", "mse_time", nl["mse_time"]),
                field("Poznámka (host, sbírka…)", "mse_note", nl["mse_note"], type="textarea"),
                field("Dílčí události", "mse_subevents", rows_to_text(nl["mse_subevents"], SUBEVENT_KEYS),
                      type="textarea", rows=4, hint="Na řádek: název | čas | detail"),
                field("Info boxy", "mse_infoboxes", rows_to_text(nl["mse_infoboxes"], INFOBOX_KEYS),
                      type="textarea", rows=4, hint="Na řádek: nadpis | text"),
                P("Mše a infoboxy se přenášejí do dalšího týdne automaticky.", cls="hint"),
                cls="box", open=True),
        hx_post=f"/api/{wid}/newsletter", **AUTOSAVE,
    )
    url = f"/api/{wid}/newsletter/html"
    return page(
        "Newsletter", "newsletter", wid,
        H2("Newsletter"),
        Div(
            Div(Div(form, cls="card"),
                Div(P(f"V newsletteru: {count(SECTION_WEEK)} akcí v týdnu, {count(SECTION_LATER)} dále, "
                      f"{count(SECTION_ELSEWHERE)} od jinud. ",
                      A("Upravit akce v Plánovači →", href=f"/planovac/{wid}")),
                    P("Které akce se objeví, určuje přepínač 📰 v Plánovači. Vzhled akce (vstupenka, barva, ruka, "
                      "odkazy) se nastavuje tamtéž po rozkliknutí.", cls="muted"),
                    cls="card")),
            Div(Div(Button("📋 Kopírovat pro e-mail", cls="btn", onclick=f"copyRich('{url}')",
                           title="Vložte do Gmailu – formátování zůstane"),
                    Button("</> Kopírovat HTML kód", cls="btn secondary",
                           onclick=f"copyUrl('{url}', 'HTML kód zkopírován ✓')"),
                    A("⬇ Stáhnout", href=f"/api/{wid}/newsletter/download", cls="btn secondary"),
                    A("↗ Otevřít", href=url, target="_blank", cls="btn secondary"),
                    cls="toolbar"),
                Iframe(src=url, id="preview-frame", cls="preview-frame", data_src=url, title="Náhled newsletteru")),
            cls="cols wide-right"),
    )


@rt("/api/{wid}/newsletter")
async def post(wid: str, req: Request):
    w = weeks.get_or_create_week(_valid_week(wid))
    f = await req.form()
    nl = w["newsletter"]
    nl.update(
        date_range=f.get("date_range", "").strip() or fmt_range(weeks.monday_of_week(w)),
        highlight_enabled=f.get("highlight_enabled") == "on",
        highlight_title=f.get("highlight_title", ""), highlight_body=f.get("highlight_body", ""),
        highlight_link=f.get("highlight_link", "").strip(),
        highlight_link_label=f.get("highlight_link_label", "").strip() or "Více informací",
        highlight_color=f.get("highlight_color", "#a76a65"),
        mse_enabled=f.get("mse_enabled") == "on", mse_time=f.get("mse_time", "").strip() or "19:00",
        mse_note=f.get("mse_note", ""),
        mse_subevents=text_to_rows(f.get("mse_subevents"), SUBEVENT_KEYS),
        mse_infoboxes=text_to_rows(f.get("mse_infoboxes"), INFOBOX_KEYS),
    )
    repo.save_week(w)
    return saved("Uloženo ✓", "previewChanged")


@rt("/api/{wid}/newsletter/html")
def get(wid: str):
    return HTMLResponse(newsletter.render_week(weeks.get_or_create_week(_valid_week(wid))))


@rt("/api/{wid}/newsletter/download")
def get(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    slug = newsletter.filename_slug(w["newsletter"]["date_range"])
    return Response(newsletter.render_week(w), media_type="text/html; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="newsletter_{slug}.html"'})


# ══ Ohlášky ═══════════════════════════════════════════════════════════════════

def ohlasky_text_box(w):
    text = ohlasky_builder.build_text(w, repo.load_settings())
    return (Div(Button("📋 Kopírovat ohlášky", cls="btn", onclick="copyFrom('ohlasky-pre', 'Ohlášky zkopírovány ✓')"),
                cls="toolbar"),
            Pre(text, id="ohlasky-pre", cls="out"))


@rt("/ohlasky/{wid}")
def get(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    g = weeks.grouped(w)

    def rows(evs):
        return [Li(flag_chip(wid, e, "ohlasky"), " ",
                   Span(f"{fmt_d(dt.date.fromisoformat(e['iso_date'])) if e['iso_date'] else e['date_text']} "
                        f"{e['time']} – {e['title']}"), style="list-style:none;margin:4px 0")
                for e in evs if not e["ignored"]]

    return page(
        "Ohlášky na mši", "ohlasky", wid,
        H2("Ohlášky na mši"),
        Div(
            Div(Div(H3("Akce v ohláškách"),
                    P("⛪ = zahrnout. Stejný přepínač je v Plánovači.", cls="muted"),
                    Ul(*rows(g[SECTION_WEEK]), style="padding:0") if g[SECTION_WEEK] else P("Žádné akce."),
                    Details(Summary("Dále"), Ul(*rows(g[SECTION_LATER]), style="padding:0"), cls="box")
                    if g[SECTION_LATER] else "",
                    cls="card"),
                Div(Form(H3("Mimořádná oznámení"),
                         field("Jedno oznámení na řádek", "adhoc", lines_to_text(w["ohlasky"]["adhoc"]),
                               type="textarea", rows=5,
                               hint="Např. výzvy z WhatsAppu: „Hledáme dobrovolníky na úklid po plese“."),
                         field("Poznámka na konec", "poznamka", w["ohlasky"]["poznamka"], type="textarea"),
                         hx_post=f"/api/{wid}/ohlasky", **AUTOSAVE),
                    P("Pravidelné bohoslužby a nadpis se upravují v ", A("Nastavení", href="/nastaveni#obecne"), ".",
                      cls="muted"),
                    cls="card")),
            Div(*ohlasky_text_box(w), id="ohlasky-text", cls="card",
                hx_get=f"/api/{wid}/ohlasky/text", hx_trigger="ohlaskyChanged from:body", hx_swap="innerHTML"),
            cls="cols"),
    )


@rt("/api/{wid}/ohlasky")
async def post(wid: str, req: Request):
    w = weeks.get_or_create_week(_valid_week(wid))
    f = await req.form()
    w["ohlasky"]["adhoc"] = text_to_lines(f.get("adhoc"))
    w["ohlasky"]["poznamka"] = f.get("poznamka", "").strip()
    repo.save_week(w)
    return saved("Uloženo ✓", "ohlaskyChanged")


@rt("/api/{wid}/ohlasky/text")
def get(wid: str):
    return ohlasky_text_box(weeks.get_or_create_week(_valid_week(wid)))


# ══ Úklid ═════════════════════════════════════════════════════════════════════

def _proposal(w):
    db = repo.load_activities_db()
    rules = repo.load_cleaning_rules()
    prop = cleaning_engine.propose(w, db["aktivity"], rules, repo.load_cleaning_history())
    return prop, db, rules


def _task_row(wid, r, locked):
    t = r["task"]
    act = r["activity"]
    ov = r["overridden"]
    if locked:
        return Tr(Td(f"{t.get('emoji', '')} {t['nazev']}"), Td(act["nazev"] if act else "—"),
                  Td(r["person"] or "—"), Td(""))
    act_opts = [Option("automaticky", value="")]
    for c in r["candidates"]:
        a = c["activity"]
        act_opts.append(Option(f"{a['nazev']} (váha {c['weight']})", value=a["id"],
                               selected=ov and act is not None and act["id"] == a["id"]))
    if ov and act and act["id"] not in {c["activity"]["id"] for c in r["candidates"]}:
        act_opts.append(Option(f"{act['nazev']} (ručně)", value=act["id"], selected=True))
    act_opts.append(Option("— tento týden nedělat —", value="-", selected=ov and not r["due"]))
    people = act.get("org", []) if act else []
    person_opts = [Option("automaticky", value="")] + [
        Option(p, value=p, selected=(p == r["person"] and ov)) for p in people]
    note = []
    if not r["due"] and not ov:
        note.append(f"tento týden ne (za {r['next_in']} týd.)" if r.get("next_in") else "tento týden ne")
    if r["fallback"]:
        note.append("nikdo z aktivit tohoto týdne nepoužívá prostor – vybráno ze všech")
    if ov:
        note.append("upraveno ručně")
    shown_act = f" → {act['nazev']}" if act and r["due"] else ""
    return Tr(
        Td(Span(f"{t.get('emoji', '')} {t['nazev']}"), Small(shown_act, cls="muted")),
        Td(Select(*act_opts, name="activity", id=f"act-{t['id']}", aria_label="Aktivita",
                  hx_post=f"/api/{wid}/uklid/override/{t['id']}", hx_trigger="change",
                  hx_target="#uklid-panel", hx_swap="innerHTML", hx_include=f"#per-{t['id']}")),
        Td(Select(*person_opts, name="person", id=f"per-{t['id']}", disabled=not people, aria_label="Kdo",
                  hx_post=f"/api/{wid}/uklid/override/{t['id']}", hx_trigger="change",
                  hx_target="#uklid-panel", hx_swap="innerHTML", hx_include=f"#act-{t['id']}")),
        Td(Small("; ".join(note), cls="muted")),
    )


def uklid_panel(w):
    wid = w["week"]
    prop, db, rules = _proposal(w)
    locked = prop["confirmed"]
    out = []
    if prop["skip"]:
        out.append(Div(f"Tento týden se neuklízí: {prop['skip']} (výjimka v Nastavení).", cls="notice ok"))
    elif locked:
        out.append(Div(Span("✓ Rozpis je potvrzený a započítaný do historie. "),
                       Button("Zrušit potvrzení", cls="btn secondary small", hx_post=f"/api/{wid}/uklid/unconfirm",
                              hx_target="#uklid-panel", hx_swap="innerHTML"),
                       cls="notice ok"))
    else:
        out.append(Div(Span("Návrh rozpisu. Zkontrolujte, případně upravte a potvrďte – teprve potom se započítá "
                            "do historie a ovlivní další týdny. "),
                       Button("✓ Potvrdit rozpis", cls="btn small", hx_post=f"/api/{wid}/uklid/confirm",
                              hx_target="#uklid-panel", hx_swap="innerHTML"),
                       cls="notice"))
    for wmsg in prop["warnings"]:
        out.append(Div(wmsg, cls="notice"))
    if not prop["skip"]:
        out.append(Div(Table(Thead(Tr(Th("Úkol"), Th("Aktivita"), Th("Kdo"), Th("Poznámka"))),
                             Tbody(*[_task_row(wid, r, locked) for r in prop["tasks"]]), cls="t"),
                       cls="tablewrap card"))
    group = cleaning_engine.group_message(prop, rules, db["drobne_ukoly_stalci"])
    lst = cleaning_engine.listecky(prop, rules)
    out.append(Div(
        Div(Div(H3("Zpráva do skupiny"),
                Div(Button("📋 Kopírovat", cls="btn small", onclick="copyFrom('uklid-group', 'Zpráva zkopírována ✓')"),
                    cls="toolbar"),
                Pre(group, id="uklid-group", cls="out"), cls="card")),
        Div(H3(f"Lístečky ({len(lst)})"),
            P("Osobní zpráva s návodem pro každého – zkopírujte a pošlete soukromě.", cls="muted"),
            *[Div(Div(Span(l["person"], style="font-weight:600"),
                      Button("📋", cls="btn small secondary", title="Kopírovat lísteček",
                             onclick=f"copyFrom('listecek-{i}', 'Lísteček zkopírován ✓')"),
                      style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px"),
                  Pre(l["text"], id=f"listecek-{i}", cls="out"))
              for i, l in enumerate(lst)] or [P("Žádné úkoly.", cls="muted")],
            cls="card"),
        cls="cols"))
    # explanation table
    table_rows = []
    for row in sorted(prop["table"], key=lambda r: (r["excluded"] is not None, -r["weight"])):
        a = row["activity"]
        table_rows.append(Tr(Td(a["nazev"]), Td(str(a["priority_score"])),
                             Td(str(row["weeks"]) + ("" if row["last"] else " (nikdy)")),
                             Td(Span(str(row["weight"]), style="font-weight:700") if not row["excluded"] else "—"),
                             Td(", ".join(a.get("org", [])) or Small("chybí", cls="muted")),
                             Td(Small(row["excluded"] or "", cls="muted"))))
    algo = rules["algoritmus"]
    out.append(Details(
        Summary("Jak se vybírá (váhy aktivit)"),
        P(f"Váha = skóre × týdny od posledního úklidu (nikdy = {algo['nikdy_neuklizeno_tydnu']}). "
          f"Úkol dostane kandidát s nejvyšší váhou, který používá daný prostor; max. {algo['max_ukolu_na_aktivitu']} "
          "úkol na aktivitu, dokud jsou jiní. Uvnitř aktivity se střídají organizátoři.", cls="muted"),
        Div(Table(Thead(Tr(Th("Aktivita"), Th("Skóre"), Th("Týdnů"), Th("Váha"), Th("Organizátoři"), Th(""))),
                  Tbody(*table_rows), cls="t"), cls="tablewrap"),
        cls="box card"))
    hist = repo.load_cleaning_history()["prirazeni"]
    acts = {a["id"]: a for a in db["aktivity"]}
    tasks = {t["id"]: t for t in rules["tezke_ukoly"]}
    recent = sorted(hist, key=lambda h: h["week"], reverse=True)[:30]
    out.append(Details(
        Summary(f"Historie ({len(hist)} záznamů)"),
        Div(Table(Thead(Tr(Th("Týden"), Th("Úkol"), Th("Aktivita"), Th("Kdo"))),
                  Tbody(*[Tr(Td(A(h["week"], href=f"/uklid/{h['week']}")),
                             Td(tasks.get(h["task"], {}).get("nazev", h["task"])),
                             Td(acts.get(h["activity"], {}).get("nazev", h["activity"])), Td(h.get("person") or ""))
                          for h in recent]), cls="t"), cls="tablewrap") if recent else P("Zatím nic.", cls="muted"),
        cls="box card"))
    out.append(Details(Summary("Stálí správci a smluvní podmínky"),
                       Ul(*[Li(f"{s['ukol']} → {s['lidi']} ({s['frekvence']})") for s in db["drobne_ukoly_stalci"]]),
                       H3("Ze smlouvy"), Ul(*[Li(x) for x in rules.get("smlouva", [])]),
                       P(A("Upravit pravidla úklidu →", href="/nastaveni#uklid")),
                       cls="box card"))
    return tuple(out)


@rt("/uklid/{wid}")
def get(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    return page("Úklid", "uklid", wid, H2("Úklidový dashboard"),
                Div(*uklid_panel(w), id="uklid-panel",
                    hx_get=f"/api/{wid}/uklid/panel", hx_trigger="uklidChanged from:body", hx_swap="innerHTML"))


@rt("/api/{wid}/uklid/panel")
def get(wid: str):
    return uklid_panel(weeks.get_or_create_week(_valid_week(wid)))


@rt("/api/{wid}/uklid/override/{task}")
async def post(wid: str, task: str, req: Request):
    w = weeks.get_or_create_week(_valid_week(wid))
    f = await req.form()
    act, person = f.get("activity", ""), f.get("person", "")
    ov = w["uklid"].setdefault("overrides", {})
    if not act and not person:
        ov.pop(task, None)
    else:
        prev = ov.get(task, {})
        if act != prev.get("activity"):
            person = ""  # person list belongs to the previous activity
        ov[task] = {"activity": act, "person": person}
    repo.save_week(w)
    return with_trigger(uklid_panel(w), "Uloženo ✓")


@rt("/api/{wid}/uklid/confirm")
def post(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    prop, _, _ = _proposal(w)
    repo.save_cleaning_history(cleaning_engine.confirm(prop, repo.load_cleaning_history()))
    w["uklid"]["confirmed"] = True
    repo.save_week(w)
    return with_trigger(uklid_panel(w), "Rozpis potvrzen ✓")


@rt("/api/{wid}/uklid/unconfirm")
def post(wid: str):
    w = weeks.get_or_create_week(_valid_week(wid))
    repo.save_cleaning_history(cleaning_engine.unconfirm(wid, repo.load_cleaning_history()))
    w["uklid"]["confirmed"] = False
    repo.save_week(w)
    return with_trigger(uklid_panel(w), "Potvrzení zrušeno")
