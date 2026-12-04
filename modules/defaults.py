"""
Seed data used the first time the hub starts (or when a file is missing).
Everything here can be edited later in the UI (tab Nastavení); the JSON files
in ``data/`` are the source of truth after the first start.
"""

DEFAULT_MSE_SUBEVENTS = [
    {"label": "Svátost smíření / duchovní rozhovor", "time": "17:30–18:45",
     "detail": "P. Petr Hruška SJ – místnost 71 | S. Simeona CJ – místnost u vrátnice"},
    {"label": "Růženec", "time": "18:15", "detail": "Sraz v průjezdu Ječná 2 – místnost 27"},
    {"label": "PoStřeH", "time": "20:10", "detail": "Examen"},
]
DEFAULT_MSE_INFOBOXES = [
    {"title": "Bar", "body": "Hledáme barmany do týmu. Přidej se k nám!"},
    {"title": "Ministrování", "body": "Přijď 12 minut přede mší do sakristie. Kdokoli se může přidat."},
    {"title": "#rytmig", "body": "Sraz v 17:00 v průjezdu Ječná 2, zvonek Rytmig."},
]

# Per-week newsletter settings; a new week copies these from the previous week.
DEFAULT_WEEK_NEWSLETTER = {
    "date_range": "",
    "highlight_enabled": False,
    "highlight_title": "",
    "highlight_body": "",
    "highlight_link": "",
    "highlight_link_label": "Více informací",
    "highlight_color": "#a76a65",
    "mse_enabled": True,
    "mse_time": "19:00",
    "mse_note": "",
    "mse_subevents": DEFAULT_MSE_SUBEVENTS,
    "mse_infoboxes": DEFAULT_MSE_INFOBOXES,
}

DEFAULT_SETTINGS = {
    "calendar": {
        "ics_url": "https://calendar.google.com/calendar/ical/prazskevkh%40gmail.com/public/basic.ics",
        "lookahead_weeks": 4,
        "cache_minutes": 30,
    },
    "matcher": {
        # Calendar events whose title contains one of these words are imported
        # as "ignorované" (no newsletter, no ohlášky, no cleaning).
        "ignore_keywords": ["porada", "schůzka týmu", "rezervace", "soukromé", "zrušeno"],
    },
    "newsletter_defaults": DEFAULT_WEEK_NEWSLETTER,
    "ohlasky": {
        "nadpis": "OHLÁŠKY VKH PRAHA",
        "pravidelne": [
            "Středa 19:00 – Studentská mše sv. v kostele sv. Ignáce",
            "Zpověď / duchovní rozhovor: 17:30–18:45 (místnost 71 / vrátnice)",
            "Růženec: 18:15 (průjezd Ječná 2)",
        ],
        "zaver": "",
    },
}

SPACES = {
    "chodba": "Chodba a schody (podkroví → knihovna)",
    "druzinsky_sal": "Družinský sál",
    "sal_vkh": "Sál VKH",
    "bar": "Bar",
    "podkrovi": "Podkroví VKH",
    "kancelar": "Kancelář VKH",
    "sklad": "Sklad VKH",
    "pokojicek": "Pokojíček",
}


def _act(id, nazev, keywords, weekday=None, time="", place="", description="",
         links=None, auto_add=False, newsletter=True, ohlasky=True, uklid=True,
         org=None, score=0, prostory=None, title=None):
    return {
        "id": id, "nazev": nazev, "title": title or nazev,
        "keywords": keywords, "aliasy": [],
        "weekday": weekday, "time": time, "place": place, "description": description,
        "links": links or [], "title_url": "", "hand": False,
        "auto_add": auto_add,
        "flags": {"newsletter": newsletter, "ohlasky": ohlasky, "uklid": uklid},
        "org": org or [], "priority_score": score, "prostory": prostory or [],
        "aktivni": True,
    }


def _link(url, label):
    return {"url": url, "label": label, "hand": False}


DEFAULT_ACTIVITIES = {
    "aktivity": [
        _act("povyk", "Pondělní vysokoškolský klub", ["povyk", "pondělní vysokoškolský", "vysokoškolský klub"],
             0, "19:00", "Družinský sál", "", [_link("www.vkhpraha.cz/povyk", "www.vkhpraha.cz/povyk")],
             org=["Jan"], score=30, prostory=["druzinsky_sal", "sal_vkh", "chodba"]),
        _act("sluzba_chudym", "Služba chudým", ["bez domova", "služba chudým", "bezdomov"],
             1, "17:45", "Místnost 27", "Přijďte pomáhat s přípravou a rozdáváním jídla a pití pro bezdomovce.",
             [_link("https://bit.ly/SluzbaChudym", "Přihlaš se zapsáním do tabulky")], auto_add=True,
             score=60, prostory=["podkrovi", "kancelar", "chodba"], title="Pomáháme lidem bez domova"),
        _act("utes", "Útes", ["útes"], 1, "18:15", "Průjezd Ječná 2", "Přijď kdykoliv.", auto_add=True,
             score=50, prostory=["podkrovi", "chodba"]),
        _act("tancirna", "Tančírna", ["tančírn", "tanec", "tančení"], 1, "18:30", "Družinský sál",
             "Budeme rádi, když dáš vědět:", [_link("https://forms.gle/GKS4a7MmbXWxMqDD8", "Přihlásit se")],
             auto_add=True, score=60, prostory=["druzinsky_sal", "chodba"], title="Tančírna v Družinské"),
        _act("ranni_modlitba", "Ranní modlitba", ["ranní modlitba", "modlitba s písmem"], 2, "7:00", "Ječná 2",
             "Pravidelná modlitba nad Písmem pokračující společnou snídaní.", auto_add=True,
             score=20, prostory=["podkrovi"], title="Ranní modlitba s Písmem"),
        _act("chill_out", "Chill out", ["chill"], 2, "16:30", "Podkroví VKH",
             "Máš před studentskou čas? Přijď chillovat do podkroví VKH. Jsi vítán kdykoliv od 16:30.",
             auto_add=True, uklid=False, prostory=["podkrovi"]),
        _act("postreh", "PoStřeH", ["postřeh"], 2, "20:10", "", "Examen", newsletter=False,
             score=60, prostory=["chodba", "podkrovi"]),
        _act("deskovky", "Deskovky", ["herní večer", "deskov", "deskové hry"], 3, "18:00", "Podkroví VKH",
             "Deskovky v podkroví (můžeš dorazit i později).", auto_add=True,
             score=40, prostory=["podkrovi", "chodba"], title="Herní večer"),
        _act("bar", "Bar", ["bar"], None, "", "", "", org=["Verča"], score=100,
             prostory=["druzinsky_sal", "sal_vkh", "chodba", "bar"]),
        _act("magisy", "Magisy", ["magis"], None, score=30, prostory=["podkrovi", "chodba"]),
        _act("rytmig", "Rytmig", ["rytmig"], None, newsletter=False, score=20, prostory=["chodba"]),
        _act("roraty", "Rorátní mše", ["rorát"], 4, "6:15", "Kostel sv. Ignáce, Ječná 2",
             "Adventní rorátní mše svatá. Svíčky zajištěny, přijď o minutu dříve.", uklid=False),
        _act("krizova_cesta", "Křížová cesta na Petříně", ["křížová cesta"], 4, "6:20", "Pohořelec",
             "Tradiční křížovou cestu v postní době. Sraz každý pátek v 6.20 na zastávce Pohořelec.", uklid=False),
        _act("jezuite", "Chodíme s jezuity", ["s jezuity"], 5, uklid=False),
        # The Wednesday mass has its own block in the newsletter and ohlášky.
        _act("mse", "Studentská mše", ["studentská mše", "mše svatá"], 2, "19:00", "Kostel sv. Ignáce",
             newsletter=False, ohlasky=False, uklid=False),
    ],
    "drobne_ukoly_stalci": [
        {"ukol": "Zalévání kytek + skládání dek", "lidi": "Eliška & Filip", "frekvence": "1× týdně"},
        {"ukol": "Doplňování toaletního papíru + pytlů do košů", "lidi": "Klára & Tomáš", "frekvence": "průběžně"},
        {"ukol": "Kontrola saponátů, hadrů a nákup pomůcek", "lidi": "Ondra & Marie", "frekvence": "1× za 14 dní"},
    ],
}

DEFAULT_CLEANING_RULES = {
    "prostory": SPACES,
    "tezke_ukoly": [
        {"id": "chodba", "nazev": "Vytření chodby a schodů", "emoji": "🧹", "prostory": ["chodba"],
         "kazdych_tydnu": 2, "aktivni": True,
         "pomucky": "Koště, smetáček, lopatka, mop a úklidové prostředky – u záchodu pod podkrovím.",
         "postup": "Zamést a vytřít chodbu a schody od podkroví až dolů ke knihovně, utřít prach na zábradlí a parapetech.",
         "zaver": "Vše vrátit na místo, lísteček vyhodit!"},
        {"id": "zachody", "nazev": "Mytí záchodů a umyvadel", "emoji": "🚽",
         "prostory": ["chodba", "podkrovi", "druzinsky_sal"], "kazdych_tydnu": 1, "aktivni": True,
         "pomucky": "Mycí prostředky a gumové rukavice – u záchodu.",
         "postup": "Umýt umyvadla a záchody (vč. záchodu u Družinského sálu).",
         "zaver": "Umyvatelné pomůcky opláchnout a vrátit na místo."},
        {"id": "odpadky", "nazev": "Vynášení odpadků", "emoji": "🗑️",
         "prostory": ["podkrovi", "druzinsky_sal"], "kazdych_tydnu": 1, "aktivni": True,
         "pomucky": "Nové pytle – ve skříňce nalevo od dřezu.",
         "postup": "Vynést odpad z podkroví a ze záchodů u Družinského sálu a pod podkrovím do popelnic na dvoře.",
         "zaver": "Doplnit pytle odpovídající velikosti (na záchodě u Družinského sálu je velký pytel!)."},
        {"id": "povrchy", "nazev": "Utírání povrchů", "emoji": "🧽", "prostory": ["podkrovi"],
         "kazdych_tydnu": 1, "aktivni": True,
         "pomucky": "Hadr – vzít z krabice na čisté hadry.",
         "postup": "Utřít linku, poličku a všechny stoly.",
         "zaver": "Hadr vyprat a dát do krabice na špinavé hadry."},
        {"id": "druzinsky_sal", "nazev": "Úklid Družinského sálu", "emoji": "🏢", "prostory": ["druzinsky_sal"],
         "kazdych_tydnu": 1, "aktivni": True,
         "pomucky": "Koště, mop a prostředky – viz manuál u myčky.",
         "postup": "Zamést (každý týden), vytřít (min. 2× měsíčně), srovnat židle, vyhodit odpadky – dle manuálu u myčky.",
         "zaver": "Vše vrátit na místo."},
    ],
    "smlouva": [
        "Chodba od podkroví ke knihovně: zamést, vytřít a utřít prach dle potřeby, min. 1× měsíčně.",
        "Družinský sál: zamést 1× týdně, vytřít min. 2× měsíčně; po každém programu uklidit dle manuálu u myčky.",
        "Podkroví, sklad, kancelář a Pokojíček: úklid dle pokynů předsedy, místopředsedy či zástupce pro prostory.",
    ],
    "algoritmus": {
        "max_ukolu_na_aktivitu": 1,
        "nikdy_neuklizeno_tydnu": 8,
        "jen_aktivity_tohoto_tydne": True,
    },
    "vyjimky": [],
    "zprava": {
        "uvod": "Ahoj všichni! 👋 Tady je rozpis úklidu na tento týden. Prosíme o dodržení pokynů:",
        "zaver": ("Nákupy pomůcek proplácí finance oproti účtence (krabička „účtenky“ v šuplíku "
                  "„kancelář“ v podkroví). Díky všem za pomoc! ✨"),
        "podekovani": ["Díky moc, jsi poklad! 💛", "Díky, že pomáháš! 🙌", "Velké díky! ✨",
                       "Děkujeme, bez tebe by to nešlo! 🌟"],
        "vtipy": [],
    },
}

DEFAULT_CLEANING_HISTORY = {"prirazeni": []}
