"""Tests for VKH Hub. Run: .venv/bin/python -m pytest -q"""

import datetime as dt
import json
import shutil
from pathlib import Path

import pytest

from modules import (calendar_fetcher, cleaning_engine, matcher, migrate, newsletter, ohlasky_builder, repo,
                     storage, weeks)
from modules.defaults import DEFAULT_ACTIVITIES

FIX = Path(__file__).parent / "fixtures"
W50 = "2026-W50"  # Monday 7. 12. 2026


@pytest.fixture(autouse=True)
def tmp_data(tmp_path):
    old = storage.DATA_DIR
    storage.set_data_dir(tmp_path / "data")
    yield tmp_path / "data"
    storage.set_data_dir(old)


def sample_events(start, end):
    return calendar_fetcher.parse_events((FIX / "sample.ics").read_bytes(), start, end)


def imported_week(wid=W50, lookahead=6):
    s = repo.load_settings()
    s["calendar"]["lookahead_weeks"] = lookahead
    repo.save_settings(s)
    w = weeks.get_or_create_week(wid)
    mon = weeks.monday_of_week(w)
    stats = weeks.import_calendar(w, sample_events(mon, mon + dt.timedelta(weeks=lookahead)),
                                  repo.load_activities_db()["aktivity"], s)
    repo.save_week(w)
    return w, stats


# ── newsletter output is unchanged from the old builder ───────────────────────

def test_newsletter_matches_old_builder_basic():
    ev = json.loads((FIX / "events.json").read_text("utf-8"))
    cfg = json.loads((FIX / "config.json").read_text("utf-8"))
    assert newsletter.render(ev, cfg) == (FIX / "newsletter_expected.html").read_text("utf-8")


def test_newsletter_matches_old_builder_all_branches():
    r = json.loads((FIX / "rich_input.json").read_text("utf-8"))
    assert newsletter.render(r["events"], r["config"]) == (FIX / "rich_expected.html").read_text("utf-8")


def test_mse_block_rendered_once_without_wednesday():
    ev = [e for e in json.loads((FIX / "events.json").read_text("utf-8")) if e["weekday"] != "Středa"]
    html = newsletter.render(ev, json.loads((FIX / "config.json").read_text("utf-8")))
    assert html.count("Studentská mše svatá") == 1


def test_dale_title_link_is_rendered():
    ev = [{"section": "Dále", "title": "Ples", "title_url": "https://ples.cz", "date": "4.4."}]
    assert 'href="https://ples.cz"' in newsletter.render(ev, {})


# ── calendar + matching ───────────────────────────────────────────────────────

def test_calendar_expands_recurrence_exdate_and_timezones():
    evs = sample_events(dt.date(2026, 12, 7), dt.date(2026, 12, 21))
    utes = [e["iso_date"] for e in evs if "ÚTES" in e["title"]]
    assert utes == ["2026-12-08"]                      # 15.12 is cancelled by EXDATE
    bar = next(e for e in evs if "Bar" in e["title"])
    assert bar["time"] == "19:00"                      # 18:00Z → Prague
    ples = sample_events(dt.date(2027, 1, 1), dt.date(2027, 2, 1))
    assert any(e["title"] == "Ples VKH, velký sál" and e["time"] == "" for e in ples)


@pytest.mark.parametrize("title,date,expected", [
    ("ÚTES – spolčo", "2026-12-08", "utes"),
    ("Tančírna v Družínské", "2026-12-08", "tancirna"),
    ("Vánoční Bar", "2026-12-10", "bar"),
    ("Povyk: přednáška", "2026-12-14", "povyk"),
    ("Rorátní mše", "2026-12-11", "roraty"),
    ("Herní večer", "2026-12-10", "deskovky"),
    ("Výlet na Říp", "2026-12-11", None),
])
def test_matcher(title, date, expected):
    acts = repo.load_activities_db()["aktivity"]
    a, _ = matcher.match_activity(title, date, acts)
    assert (a["id"] if a else None) == expected


def test_ignore_keywords():
    assert matcher.is_ignored("Porada výboru", ["porada"])
    assert not matcher.is_ignored("Útes", ["porada"])


# ── weeks ─────────────────────────────────────────────────────────────────────

def test_new_week_contains_regular_activities():
    w = weeks.get_or_create_week(W50)
    ids = {e["activity_id"] for e in w["events"]}
    assert {"utes", "tancirna", "sluzba_chudym", "deskovky"} <= ids
    assert "povyk" not in ids  # not auto_add


def test_calendar_import_links_dedupes_and_classifies():
    w, stats = imported_week()
    g = weeks.grouped(w)
    week_titles = {e["title"]: e for e in g["tyden"]}
    utes = [e for e in g["tyden"] if e["activity_id"] == "utes"]
    assert len(utes) == 1 and utes[0]["cal_uid"] == "utes-weekly@test"   # linked, not duplicated
    assert week_titles["Porada výboru"]["ignored"] and not any(week_titles["Porada výboru"]["flags"].values())
    bar = next(e for e in g["tyden"] if e["activity_id"] == "bar")
    assert bar["flags"]["uklid"] and bar["time"] == "19:00"
    assert week_titles["Výlet na Říp"]["activity_id"] is None
    later = {e["activity_id"] or e["title"] for e in g["dale"]}
    assert "povyk" in later and "Ples VKH, velký sál" in later
    assert "utes" not in later                       # weekly activity not repeated in Dále
    # importing again adds nothing
    s = repo.load_settings()
    mon = weeks.monday_of_week(w)
    again = weeks.import_calendar(w, sample_events(mon, mon + dt.timedelta(weeks=6)),
                                  repo.load_activities_db()["aktivity"], s)
    assert again["new"] == 0 and again["linked"] == 0


def test_event_missing_from_calendar_is_flagged():
    w, _ = imported_week()
    mon = weeks.monday_of_week(w)
    evs = [e for e in sample_events(mon, mon + dt.timedelta(weeks=6)) if e["uid"] != "bar-xmas@test"]
    stats = weeks.import_calendar(w, evs, repo.load_activities_db()["aktivity"], repo.load_settings())
    assert stats["missing"] == 1
    assert next(e for e in w["events"] if e["cal_uid"] == "bar-xmas@test")["cal_missing"]


def test_next_week_carries_future_events_only():
    imported_week()
    w51 = weeks.get_or_create_week("2026-W51")
    g = weeks.grouped(w51)
    assert any(e["activity_id"] == "povyk" for e in g["tyden"])      # 14.12 moved into "V týdnu"
    assert any(e["title"] == "Ples VKH, velký sál" for e in g["dale"])
    assert not any(e["title"] == "Výlet na Říp" for e in w51["events"])   # past event not carried
    assert weeks.carry_from_previous(w51) == 0                          # idempotent


def test_assign_activity_learns_alias():
    w, _ = imported_week()
    ev = next(e for e in w["events"] if e["title"] == "Výlet na Říp")
    weeks.assign_activity(w, ev, repo.activities_by_id()["magisy"])
    assert ev["activity_id"] == "magisy"
    a, score = matcher.match_activity("Výlet na Říp", "2027-03-01", repo.load_activities_db()["aktivity"])
    assert a["id"] == "magisy" and score == 1000


def test_newsletter_from_week_uses_flags():
    w, _ = imported_week()
    html = newsletter.render_week(w)
    assert "Útes" in html and "Porada výboru" not in html
    for e in w["events"]:
        if e["activity_id"] == "utes":
            e["flags"]["newsletter"] = False
    assert "Útes" not in newsletter.render_week(w)


# ── cleaning ──────────────────────────────────────────────────────────────────

def _setup_orgs():
    db = repo.load_activities_db()
    for a in db["aktivity"]:
        a["org"] = {"bar": ["Verča", "Petr"], "utes": ["Anna"], "tancirna": ["Tom", "Eva"]}.get(a["id"], ["X"])
    repo.save_activities_db(db)


def _propose(w):
    return cleaning_engine.propose(w, repo.load_activities_db()["aktivity"], repo.load_cleaning_rules(),
                                   repo.load_cleaning_history())


def test_cleaning_respects_spaces_and_limits():
    _setup_orgs()
    w, _ = imported_week()
    p = _propose(w)
    meeting = cleaning_engine.activities_meeting_this_week(w)
    used = [r["activity"]["id"] for r in p["tasks"] if r["due"] and r["activity"]]
    assert len(used) == len(set(used))               # max 1 task per activity
    for r in p["tasks"]:
        if r["due"] and r["activity"]:
            assert set(r["activity"]["prostory"]) & set(r["task"]["prostory"])
            assert r["activity"]["id"] in meeting
    druzak = next(r for r in p["tasks"] if r["task"]["id"] == "druzinsky_sal")
    assert druzak["activity"]["id"] in {"bar", "tancirna"}   # only those use Družinský sál this week


def test_cleaning_rotation_and_history():
    _setup_orgs()
    w, _ = imported_week()
    w["uklid"]["overrides"] = {"chodba": {"activity": "bar", "person": ""}}
    p = _propose(w)
    chodba = next(r for r in p["tasks"] if r["task"]["id"] == "chodba")
    assert chodba["activity"]["id"] == "bar" and chodba["person"] == "Verča"
    repo.save_cleaning_history(cleaning_engine.confirm(p, repo.load_cleaning_history()))
    # next week: bar cleaned 1 week ago → lower weight; when bar cleans again, Petr's turn
    w51 = weeks.get_or_create_week("2026-W51")
    w51["events"].append(weeks.event_from_activity(repo.activities_by_id()["bar"], dt.date(2026, 12, 17)))
    w51["uklid"]["overrides"] = {"chodba": {"activity": "bar", "person": ""}}
    p2 = _propose(w51)
    assert next(r for r in p2["tasks"] if r["task"]["id"] == "chodba")["person"] == "Petr"
    bar_row = next(r for r in p2["table"] if r["activity"]["id"] == "bar")
    assert bar_row["weeks"] == 1 and bar_row["weight"] == 100


def test_cleaning_weight_formula_and_never_cleaned():
    _setup_orgs()
    w, _ = imported_week()
    p = _propose(w)
    never = repo.load_cleaning_rules()["algoritmus"]["nikdy_neuklizeno_tydnu"]
    row = next(r for r in p["table"] if r["activity"]["id"] == "utes")
    assert row["weight"] == 50 * never


def test_cleaning_exception_skips_week():
    r = repo.load_cleaning_rules()
    r["vyjimky"] = [{"id": "x", "typ": "bez_uklidu", "od": "2026-12-01", "do": "2026-12-31", "poznamka": "Vánoce"}]
    repo.save_cleaning_rules(r)
    w, _ = imported_week()
    p = _propose(w)
    assert p["skip"] == "Vánoce" and p["tasks"] == []
    assert "Vánoce" in cleaning_engine.group_message(p, r, [])


def test_cleaning_messages():
    _setup_orgs()
    w, _ = imported_week()
    p = _propose(w)
    rules = repo.load_cleaning_rules()
    msg = cleaning_engine.group_message(p, rules, repo.load_activities_db()["drobne_ukoly_stalci"])
    assert "ÚKLID" in msg and "Stálí správci" in msg
    lst = cleaning_engine.listecky(p, rules)
    assert lst and all("Pomůcky" in l["text"] for l in lst)


# ── ohlášky ───────────────────────────────────────────────────────────────────

def test_ohlasky_text():
    w, _ = imported_week()
    w["ohlasky"]["adhoc"] = ["Hledáme dobrovolníky"]
    text = ohlasky_builder.build_text(w, repo.load_settings())
    assert "Útes" in text and "Porada" not in text and "Hledáme dobrovolníky" in text


# ── migration ─────────────────────────────────────────────────────────────────

def test_migration_from_old_files(tmp_path):
    root = tmp_path / "old"
    root.mkdir()
    shutil.copy(FIX / "events.json", root / "events.json")
    shutil.copy(FIX / "config.json", root / "config.json")
    shutil.copy(Path(__file__).parent.parent / "akce.json", root / "akce.json")
    log = migrate.run(root)
    assert any("2026-W12" in l for l in log)
    w = repo.load_week("2026-W12")
    assert len(w["events"]) == 5
    assert any(e["activity_id"] == "utes" for e in w["events"])
    # the migrated week renders the same newsletter as the old app did
    assert newsletter.render_week(w) == (FIX / "newsletter_expected.html").read_text("utf-8")
    assert migrate.run(root) == []  # runs only once


# ── HTTP smoke test ───────────────────────────────────────────────────────────

def test_http_smoke():
    from starlette.testclient import TestClient
    from ui.app import app
    c = TestClient(app)
    w, _ = imported_week()
    for url in ["/", f"/planovac/{W50}", f"/ohlasky/{W50}", f"/uklid/{W50}", f"/newsletter/{W50}", "/nastaveni",
                f"/api/{W50}/newsletter/html", f"/api/{W50}/ohlasky/text", f"/api/{W50}/list", "/app.css",
                "/vendor/htmx-2.0.7.min.js"]:
        r = c.get(url)
        assert r.status_code == 200, url
    eid = next(e["id"] for e in w["events"] if e["activity_id"] == "utes")
    r = c.post(f"/api/{W50}/e/{eid}/flag/newsletter")
    assert r.status_code == 200 and "chip" in r.text
    assert not repo.find_event(repo.load_week(W50), eid)["flags"]["newsletter"]
    r = c.post(f"/api/{W50}/e/{eid}", data={"title": "Útes nově", "iso_date": "2026-12-08", "time": "18:15",
                                             "activity_id": "utes", "links": "https://a.cz | A"})
    assert r.status_code == 200 and "Útes nově" in r.text            # OOB summary update
    ev = repo.find_event(repo.load_week(W50), eid)
    assert ev["title"] == "Útes nově" and ev["links"][0]["label"] == "A"
    r = c.post(f"/api/{W50}/e/new", data={"activity_id": "bar"})
    assert r.status_code == 200 and "data-open-now" in r.text
    assert c.post(f"/api/{W50}/uklid/confirm").status_code == 200
    assert repo.load_cleaning_history()["prirazeni"]
    assert c.post("/api/raw/settings", data={"json": "{nope"}).headers["HX-Trigger"].count("Chyba") == 1
    assert c.post("/api/aktivity-new").status_code == 200
    assert c.get("/planovac/nesmysl").status_code == 404
    r = c.get(f"/api/{W50}/newsletter/download")
    assert "attachment" in r.headers["content-disposition"]


def test_empty_exception_does_not_apply():
    _setup_orgs()
    r = repo.load_cleaning_rules()
    r["vyjimky"] = [{"id": "x", "typ": "bez_uklidu", "od": "", "do": "", "poznamka": ""},
                    {"id": "y", "typ": "pauza_aktivity", "aktivita": "bar", "od": "", "do": ""}]
    repo.save_cleaning_rules(r)
    w, _ = imported_week()
    p = _propose(w)
    assert p["skip"] is None
    assert any(r["activity"] and r["activity"]["id"] == "bar" for r in p["tasks"])
