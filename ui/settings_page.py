"""Tab „Nastavení“ – everything that changes from year to year, editable without code."""

from __future__ import annotations

import json

from fasthtml.common import (H2, H3, A, Button, Details, Div, Form, Input, Label, Nav, P, Section, Small, Span,
                             Summary, Textarea)
from starlette.requests import Request

from modules import repo, storage
from modules.dates import CS_DAYS
from ui.app import rt
from ui.layout import (AUTOSAVE, check, csv_to_list, field, lines_to_text, links_to_text, page, rows_to_text,
                       saved, select, text_to_lines, text_to_links, text_to_rows, with_trigger)

STALCI_KEYS = ["ukol", "lidi", "frekvence"]
EXC_TYPES = [("bez_uklidu", "Týden bez úklidu (prázdniny…)"),
             ("pauza_aktivity", "Aktivita má pauzu"),
             ("zakaz_ukolu", "Aktivita nedělá úkol")]

RAW_FILES = {
    "settings": ("Obecné nastavení", lambda: storage.SETTINGS_FILE, repo.load_settings),
    "activities_db": ("Aktivity a stálci", lambda: storage.ACTIVITIES_FILE, repo.load_activities_db),
    "cleaning_rules": ("Pravidla úklidu", lambda: storage.CLEANING_RULES_FILE, repo.load_cleaning_rules),
    "cleaning_history": ("Historie úklidu", lambda: storage.CLEANING_HISTORY_FILE, repo.load_cleaning_history),
}


def space_checks(name: str, selected: list[str], spaces: dict):
    return Div(Span("Prostory", cls="muted", style="display:block;font-size:.75rem;font-weight:700;"
                                                  "text-transform:uppercase"),
               *[Label(Input(type="checkbox", name=name, value=k, checked=k in selected), v, cls="chk")
                 for k, v in spaces.items()],
               style="margin-bottom:10px")


# ── activities ────────────────────────────────────────────────────────────────

def activity_card(a: dict, spaces: dict, open_=False):
    aid = a["id"]
    day = CS_DAYS[a["weekday"]] if a["weekday"] is not None else "nepravidelně"
    warn = []
    if a["flags"]["uklid"] and a["priority_score"] > 0 and not a["org"]:
        warn.append(Span("chybí organizátoři", cls="badge warn"))
    return Details(
        Summary(Span(a["nazev"], style="font-weight:600"), " ",
                Small(f"{day} · skóre {a['priority_score']}" + ("" if a.get("aktivni", True) else " · neaktivní"),
                      cls="muted"), " ", *warn),
        Form(
            Div(field("Název (interní)", "nazev", a["nazev"]),
                field("Název v newsletteru / ohláškách", "title", a["title"]), cls="grid2"),
            Div(field("Klíčová slova pro kalendář", "keywords", ", ".join(a["keywords"]),
                      hint="Oddělte čárkou. Stačí začátek slova („tančírn“). Bez diakritiky i s ní."),
                field("Naučené názvy z kalendáře", "aliasy", ", ".join(a["aliasy"]),
                      hint="Doplňuje se samo, když v Plánovači přiřadíte aktivitu."), cls="grid2"),
            Div(select("Den v týdnu", "weekday", [("", "nepravidelně")] + [(str(i), d) for i, d in enumerate(CS_DAYS)],
                       "" if a["weekday"] is None else a["weekday"]),
                field("Čas", "time", a["time"]), field("Místo", "place", a["place"]), cls="grid3"),
            field("Popis do newsletteru", "description", a["description"], type="textarea"),
            Div(field("Odkazy", "links", links_to_text(a["links"]), type="textarea", hint="URL | popisek, jeden na řádek"),
                Div(field("Odkaz na název", "title_url", a["title_url"]), check("🖐 ruka u názvu", "hand", a["hand"])),
                cls="grid2"),
            Div(check("Přidávat automaticky každý týden", "auto_add", a["auto_add"]),
                check("Aktivní", "aktivni", a.get("aktivni", True))),
            Div(Span("Výchozí příznaky: ", cls="muted"),
                check("📰 newsletter", "f_newsletter", a["flags"]["newsletter"]),
                check("⛪ ohlášky", "f_ohlasky", a["flags"]["ohlasky"]),
                check("🧹 úklid", "f_uklid", a["flags"]["uklid"])),
            H3("Úklid"),
            Div(field("Organizátoři", "org", ", ".join(a["org"]),
                      hint="Oddělte čárkou. Při úklidu se mezi sebou střídají."),
                field("Prioritní skóre zátěže", "priority_score", a["priority_score"], type="number", min="0",
                      hint="Vyšší = víc lidí/nepořádku = častěji úklid. 0 = neuklízí."), cls="grid2"),
            space_checks("prostory", a["prostory"], spaces),
            hx_post=f"/api/aktivity/{aid}", **AUTOSAVE,
        ),
        Button("Smazat aktivitu", cls="btn danger small", hx_delete=f"/api/aktivity/{aid}",
               hx_target="#aktivity-list", hx_swap="innerHTML", hx_confirm=f"Smazat aktivitu „{a['nazev']}“?"),
        cls="ev", id=f"act-{aid}", open=open_, style="padding:0 12px 12px",
    )


def activities_list(open_id=None):
    db = repo.load_activities_db()
    spaces = repo.load_cleaning_rules()["prostory"]
    return tuple(activity_card(a, spaces, a["id"] == open_id) for a in db["aktivity"])


@rt("/api/aktivity/{aid}")
async def post(aid: str, req: Request):
    f = await req.form()
    db = repo.load_activities_db()
    a = next((x for x in db["aktivity"] if x["id"] == aid), None)
    if not a:
        return saved("Aktivita nenalezena – obnovte stránku")
    wd = f.get("weekday", "")
    try:
        score = max(0, int(f.get("priority_score") or 0))
    except ValueError:
        score = a["priority_score"]
    a.update(
        nazev=f.get("nazev", "").strip() or a["nazev"], title=f.get("title", "").strip(),
        keywords=csv_to_list(f.get("keywords")), aliasy=csv_to_list(f.get("aliasy")),
        weekday=int(wd) if wd != "" else None, time=f.get("time", "").strip(), place=f.get("place", "").strip(),
        description=f.get("description", ""), links=text_to_links(f.get("links")),
        title_url=f.get("title_url", "").strip(), hand=f.get("hand") == "on",
        auto_add=f.get("auto_add") == "on", aktivni=f.get("aktivni") == "on",
        flags={"newsletter": f.get("f_newsletter") == "on", "ohlasky": f.get("f_ohlasky") == "on",
               "uklid": f.get("f_uklid") == "on"},
        org=csv_to_list(f.get("org")), priority_score=score, prostory=f.getlist("prostory"),
    )
    a["title"] = a["title"] or a["nazev"]
    repo.save_activities_db(db)
    return saved()


@rt("/api/aktivity-new")
def post():
    db = repo.load_activities_db()
    a = repo._norm_activity({"nazev": "Nová aktivita"})
    db["aktivity"].append(a)
    repo.save_activities_db(db)
    return with_trigger(activities_list(open_id=a["id"]), "Přidáno – vyplňte údaje")


@rt("/api/aktivity/{aid}")
def delete(aid: str):
    db = repo.load_activities_db()
    db["aktivity"] = [a for a in db["aktivity"] if a["id"] != aid]
    repo.save_activities_db(db)
    return with_trigger(activities_list(), "Smazáno")


# ── cleaning tasks ────────────────────────────────────────────────────────────

def task_card(t: dict, spaces: dict, open_=False):
    tid = t["id"]
    return Details(
        Summary(Span(f"{t.get('emoji', '')} {t['nazev']}", style="font-weight:600"), " ",
                Small(f"každých {t.get('kazdych_tydnu', 1)} týd." + ("" if t.get("aktivni", True) else " · vypnuto"),
                      cls="muted")),
        Form(
            Div(field("Název", "nazev", t["nazev"]), field("Emoji", "emoji", t.get("emoji", "")),
                field("Každých N týdnů", "kazdych_tydnu", t.get("kazdych_tydnu", 1), type="number", min="1"),
                cls="grid3"),
            space_checks("prostory", t.get("prostory", []), spaces),
            P("Úkol může dostat jen aktivita, která používá aspoň jeden z vybraných prostorů.", cls="hint"),
            field("Pomůcky (kde vzít)", "pomucky", t.get("pomucky", ""), type="textarea"),
            field("Postup", "postup", t.get("postup", ""), type="textarea"),
            field("Na závěr (kam vrátit…)", "zaver", t.get("zaver", ""), type="textarea"),
            check("Aktivní", "aktivni", t.get("aktivni", True)),
            hx_post=f"/api/ukoly/{tid}", **AUTOSAVE,
        ),
        Button("Smazat úkol", cls="btn danger small", hx_delete=f"/api/ukoly/{tid}", hx_target="#ukoly-list",
               hx_swap="innerHTML", hx_confirm=f"Smazat úkol „{t['nazev']}“?"),
        cls="ev", open=open_, style="padding:0 12px 12px",
    )


def tasks_list(open_id=None):
    r = repo.load_cleaning_rules()
    return tuple(task_card(t, r["prostory"], t["id"] == open_id) for t in r["tezke_ukoly"])


@rt("/api/ukoly/{tid}")
async def post(tid: str, req: Request):
    f = await req.form()
    r = repo.load_cleaning_rules()
    t = next((x for x in r["tezke_ukoly"] if x["id"] == tid), None)
    if not t:
        return saved("Úkol nenalezen – obnovte stránku")
    try:
        every = max(1, int(f.get("kazdych_tydnu") or 1))
    except ValueError:
        every = t.get("kazdych_tydnu", 1)
    t.update(nazev=f.get("nazev", "").strip() or t["nazev"], emoji=f.get("emoji", "").strip(),
             kazdych_tydnu=every, prostory=f.getlist("prostory"), pomucky=f.get("pomucky", "").strip(),
             postup=f.get("postup", "").strip(), zaver=f.get("zaver", "").strip(), aktivni=f.get("aktivni") == "on")
    repo.save_cleaning_rules(r)
    return saved()


@rt("/api/ukoly-new")
def post():
    r = repo.load_cleaning_rules()
    t = {"id": repo.new_id(), "nazev": "Nový úkol", "emoji": "🧽", "prostory": [], "kazdych_tydnu": 1,
         "aktivni": True, "pomucky": "", "postup": "", "zaver": ""}
    r["tezke_ukoly"].append(t)
    repo.save_cleaning_rules(r)
    return with_trigger(tasks_list(open_id=t["id"]), "Přidáno – vyplňte údaje")


@rt("/api/ukoly/{tid}")
def delete(tid: str):
    r = repo.load_cleaning_rules()
    r["tezke_ukoly"] = [t for t in r["tezke_ukoly"] if t["id"] != tid]
    repo.save_cleaning_rules(r)
    return with_trigger(tasks_list(), "Smazáno")


# ── exceptions ────────────────────────────────────────────────────────────────

def exception_row(v: dict, acts: list[dict], tasks: list[dict]):
    vid = v["id"]
    return Div(
        Form(
            Div(select("Typ", "typ", EXC_TYPES, v.get("typ", "bez_uklidu")),
                select("Aktivita", "aktivita", [("", "—")] + [(a["id"], a["nazev"]) for a in acts], v.get("aktivita", "")),
                select("Úkol", "ukol", [("", "všechny")] + [(t["id"], t["nazev"]) for t in tasks], v.get("ukol", "")),
                cls="grid3"),
            Div(field("Od", "od", v.get("od", ""), type="date"), field("Do", "do", v.get("do", ""), type="date"),
                field("Poznámka", "poznamka", v.get("poznamka", "")), cls="grid3"),
            hx_post=f"/api/vyjimky/{vid}", **AUTOSAVE,
        ),
        Button("Smazat výjimku", cls="btn danger small", hx_delete=f"/api/vyjimky/{vid}", hx_target="#vyjimky-list",
               hx_swap="innerHTML"),
        cls="card",
    )


def exceptions_list():
    r = repo.load_cleaning_rules()
    acts = repo.load_activities_db()["aktivity"]
    rows = [exception_row(v, acts, r["tezke_ukoly"]) for v in r.get("vyjimky", [])]
    return tuple(rows) or (P("Žádné výjimky.", cls="muted"),)


@rt("/api/vyjimky-new")
def post():
    r = repo.load_cleaning_rules()
    r.setdefault("vyjimky", []).append({"id": repo.new_id(), "typ": "bez_uklidu", "aktivita": "", "ukol": "",
                                        "od": "", "do": "", "poznamka": ""})
    repo.save_cleaning_rules(r)
    return with_trigger(exceptions_list(), "Přidáno")


@rt("/api/vyjimky/{vid}")
async def post(vid: str, req: Request):
    f = await req.form()
    r = repo.load_cleaning_rules()
    v = next((x for x in r.get("vyjimky", []) if x.get("id") == vid), None)
    if not v:
        return saved("Výjimka nenalezena – obnovte stránku")
    v.update({k: f.get(k, "").strip() for k in ("typ", "aktivita", "ukol", "od", "do", "poznamka")})
    repo.save_cleaning_rules(r)
    return saved()


@rt("/api/vyjimky/{vid}")
def delete(vid: str):
    r = repo.load_cleaning_rules()
    r["vyjimky"] = [x for x in r.get("vyjimky", []) if x.get("id") != vid]
    repo.save_cleaning_rules(r)
    return with_trigger(exceptions_list(), "Smazáno")


# ── misc forms ────────────────────────────────────────────────────────────────

@rt("/api/nastaveni/obecne")
async def post(req: Request):
    f = await req.form()
    s = repo.load_settings()
    s["calendar"]["ics_url"] = f.get("ics_url", "").strip()
    for k, lo in (("lookahead_weeks", 1), ("cache_minutes", 0)):
        try:
            s["calendar"][k] = max(lo, int(f.get(k) or lo))
        except ValueError:
            pass
    s["matcher"]["ignore_keywords"] = csv_to_list(f.get("ignore_keywords"))
    s["ohlasky"].update(nadpis=f.get("nadpis", "").strip(), pravidelne=text_to_lines(f.get("pravidelne")),
                        zaver=f.get("zaver", "").strip())
    repo.save_settings(s)
    return saved()


@rt("/api/nastaveni/uklid")
async def post(req: Request):
    f = await req.form()
    r = repo.load_cleaning_rules()
    algo = r["algoritmus"]
    for k, lo in (("max_ukolu_na_aktivitu", 1), ("nikdy_neuklizeno_tydnu", 1)):
        try:
            algo[k] = max(lo, int(f.get(k) or lo))
        except ValueError:
            pass
    algo["jen_aktivity_tohoto_tydne"] = f.get("jen_aktivity_tohoto_tydne") == "on"
    spaces = {row["id"]: row["nazev"] for row in text_to_rows(f.get("prostory"), ["id", "nazev"]) if row["id"]}
    if spaces:
        r["prostory"] = spaces
    r["smlouva"] = text_to_lines(f.get("smlouva"))
    r["zprava"].update(uvod=f.get("uvod", "").strip(), zaver=f.get("zaver", "").strip(),
                       podekovani=text_to_lines(f.get("podekovani")), vtipy=text_to_lines(f.get("vtipy")))
    repo.save_cleaning_rules(r)
    db = repo.load_activities_db()
    db["drobne_ukoly_stalci"] = text_to_rows(f.get("stalci"), STALCI_KEYS)
    repo.save_activities_db(db)
    return saved()


@rt("/api/raw/{name}")
async def post(name: str, req: Request):
    if name not in RAW_FILES:
        return saved("Neznámý soubor")
    f = await req.form()
    try:
        data = json.loads(f.get("json", ""))
    except json.JSONDecodeError as e:
        return saved(f"Chyba v JSON: řádek {e.lineno}, {e.msg}")
    storage.write_json(RAW_FILES[name][1](), data)
    return saved("Soubor uložen ✓ – obnovte stránku")


# ── page ──────────────────────────────────────────────────────────────────────

@rt("/nastaveni")
def get():
    s = repo.load_settings()
    r = repo.load_cleaning_rules()
    db = repo.load_activities_db()
    algo = r["algoritmus"]
    general = Form(
        field("Adresa kalendáře (iCal .ics)", "ics_url", s["calendar"]["ics_url"],
              hint="Google Kalendář → Nastavení kalendáře → „Veřejná adresa ve formátu iCal“ "
                   "(nebo „Tajná adresa“, pokud kalendář není veřejný)."),
        Div(field("Načítat týdnů dopředu", "lookahead_weeks", s["calendar"]["lookahead_weeks"], type="number", min="1"),
            field("Cache (minuty)", "cache_minutes", s["calendar"]["cache_minutes"], type="number", min="0"),
            cls="grid2"),
        field("Ignorovaná slova v názvu akce", "ignore_keywords", ", ".join(s["matcher"]["ignore_keywords"]),
              hint="Akce s tímto slovem (např. „porada“) se nedostane do newsletteru, ohlášek ani úklidu."),
        H3("Ohlášky"),
        field("Nadpis", "nadpis", s["ohlasky"]["nadpis"]),
        field("Pravidelné bohoslužby (řádek = položka)", "pravidelne", lines_to_text(s["ohlasky"]["pravidelne"]),
              type="textarea", rows=4),
        field("Závěr", "zaver", s["ohlasky"]["zaver"], type="textarea"),
        hx_post="/api/nastaveni/obecne", **AUTOSAVE,
    )
    cleaning = Form(
        Div(field("Max. úkolů na aktivitu za týden", "max_ukolu_na_aktivitu", algo["max_ukolu_na_aktivitu"],
                  type="number", min="1"),
            field("„Nikdy neuklízeli“ = týdnů", "nikdy_neuklizeno_tydnu", algo["nikdy_neuklizeno_tydnu"],
                  type="number", min="1"), cls="grid2"),
        check("Losovat jen z aktivit, které se tento týden scházejí (🧹 v Plánovači)", "jen_aktivity_tohoto_tydne",
              algo["jen_aktivity_tohoto_tydne"]),
        field("Prostory", "prostory", rows_to_text([{"id": k, "nazev": v} for k, v in r["prostory"].items()],
                                                   ["id", "nazev"]),
              type="textarea", rows=6, hint="Na řádek: id | název. Id používají aktivity a úkoly – neměňte ho zbytečně."),
        field("Stálí správci (drobné úkoly)", "stalci", rows_to_text(db["drobne_ukoly_stalci"], STALCI_KEYS),
              type="textarea", rows=4, hint="Na řádek: úkol | lidé | frekvence"),
        field("Úvod skupinové zprávy", "uvod", r["zprava"]["uvod"], type="textarea"),
        field("Závěr skupinové zprávy (proplácení…)", "zaver", r["zprava"]["zaver"], type="textarea"),
        Div(field("Poděkování na lísteček (řádek = varianta)", "podekovani", lines_to_text(r["zprava"]["podekovani"]),
                  type="textarea", rows=4),
            field("Vtipy o uklízení (volitelné)", "vtipy", lines_to_text(r["zprava"]["vtipy"]), type="textarea", rows=4),
            cls="grid2"),
        field("Podmínky ze smlouvy (pro přehled)", "smlouva", lines_to_text(r.get("smlouva", [])), type="textarea", rows=4),
        hx_post="/api/nastaveni/uklid", **AUTOSAVE,
    )
    raw = [Details(Summary(f"{label} ({fn().name})"),
                   Form(Textarea(json.dumps(loader(), ensure_ascii=False, indent=2), name="json", rows=18,
                                 style="font-family:ui-monospace,monospace;font-size:12px"),
                        Button("Uložit soubor", cls="btn small", style="margin-top:6px"),
                        hx_post=f"/api/raw/{key}", hx_swap="none"),
                   cls="box")
           for key, (label, fn, loader) in RAW_FILES.items()]
    return page(
        "Nastavení", "nastaveni", None,
        H2("Nastavení"),
        Nav(A("Aktivity", href="#aktivity"), A("Úklidové úkoly", href="#ukoly"), A("Výjimky", href="#vyjimky"),
            A("Úklid – obecně", href="#uklid"), A("Kalendář a ohlášky", href="#obecne"), A("Data (JSON)", href="#data"),
            cls="subnav"),
        P("Vše se ukládá automaticky při psaní.", cls="muted"),
        Section(H2("Aktivity"),
                P("Aktivita = pravidelná nebo opakovaná akce. Určuje, jak se pozná v kalendáři, co se napíše do "
                  "newsletteru a jak se počítá do úklidu.", cls="muted"),
                Button("+ Nová aktivita", cls="btn secondary", hx_post="/api/aktivity-new", hx_target="#aktivity-list",
                       hx_swap="innerHTML", style="margin-bottom:10px"),
                Div(*activities_list(), id="aktivity-list"), id="aktivity", cls="card"),
        Section(H2("Těžké úklidové úkoly (rotují)"),
                Button("+ Nový úkol", cls="btn secondary", hx_post="/api/ukoly-new", hx_target="#ukoly-list",
                       hx_swap="innerHTML", style="margin-bottom:10px"),
                Div(*tasks_list(), id="ukoly-list"), id="ukoly", cls="card"),
        Section(H2("Výjimky"),
                P("Prázdniny, zkouškové, aktivita na pauze, aktivita která určitý úkol nedělá… "
                  "Výjimka s datem platí jen v daném období; bez data se „týden bez úklidu“ a „pauza“ neuplatní.", cls="muted"),
                Button("+ Nová výjimka", cls="btn secondary", hx_post="/api/vyjimky-new", hx_target="#vyjimky-list",
                       hx_swap="innerHTML", style="margin-bottom:10px"),
                Div(*exceptions_list(), id="vyjimky-list"), id="vyjimky", cls="card"),
        Section(H2("Úklid – obecně"), cleaning, id="uklid", cls="card"),
        Section(H2("Kalendář a ohlášky"), general, id="obecne", cls="card"),
        Section(H2("Data (pokročilé)"),
                P(f"Všechna data jsou ve složce {storage.DATA_DIR}. Týdny jsou v podsložce weeks/ (jeden soubor na "
                  "týden = zároveň archiv). Úpravy tady přepíšou celý soubor.", cls="muted"),
                *raw, id="data", cls="card"),
    )
