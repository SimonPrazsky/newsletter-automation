"""
Úklid engine – who does the heavy rotating tasks this week.

Algorithm (deterministic, explainable – the dashboard shows the whole table):

1. A task is *due* if it was never done or ``kazdych_tydnu`` weeks have passed.
2. Candidates for a task = active activities with cleaning enabled, a positive
   priority score, that use at least one of the task's spaces
   (``aktivita.prostory ∩ ukol.prostory``) and are not excluded by an exception.
   If ``jen_aktivity_tohoto_tydne`` is on, only activities that meet this week
   (an event with the 🧹 flag) are used – unless nobody qualifies, then all.
3. Weight = priority_score × weeks since the activity last cleaned
   (never → ``nikdy_neuklizeno_tydnu``). Highest weight wins; ties → higher score → id.
   An activity gets at most ``max_ukolu_na_aktivitu`` tasks per week while
   others are available.
4. Inside the activity the organisers rotate: the person whose last cleaning
   is the oldest (never = first) is chosen.

Manual overrides per week are applied on top; "Potvrdit rozpis" writes the
result to ``cleaning_history.json`` so future weeks take it into account.
"""

from __future__ import annotations

import datetime as dt
import hashlib

from .dates import fmt_d, fmt_range, monday_from_week_id, weeks_between
from .repo import SECTION_WEEK, section_of


# ── helpers ───────────────────────────────────────────────────────────────────

def _in_range(day: dt.date, od: str, do: str) -> bool:
    """A date range needs at least one end filled in – a freshly added, empty
    exception must not silently apply to every week."""
    if not od and not do:
        return False
    try:
        a = dt.date.fromisoformat(od) if od else dt.date.min
        b = dt.date.fromisoformat(do) if do else dt.date.max
    except ValueError:
        return False
    return a <= day <= b


def _week_monday(wid: str) -> dt.date:
    return monday_from_week_id(wid)


def week_skip_reason(monday: dt.date, rules: dict) -> str | None:
    for v in rules.get("vyjimky", []):
        if v.get("typ") == "bez_uklidu" and _in_range(monday, v.get("od", ""), v.get("do", "")):
            return v.get("poznamka") or "týden bez úklidu"
    return None


def excluded(activity_id: str, task_id: str, monday: dt.date, rules: dict) -> str | None:
    for v in rules.get("vyjimky", []):
        if v.get("aktivita") != activity_id:
            continue
        if v.get("typ") == "pauza_aktivity" and _in_range(monday, v.get("od", ""), v.get("do", "")):
            return f"pauza: {v.get('poznamka') or 'výjimka'}"
        if v.get("typ") == "zakaz_ukolu" and v.get("ukol") in ("", None, task_id):
            return f"nedělá tento úkol: {v.get('poznamka') or 'výjimka'}"
    return None


def _history_before(history: dict, wid: str) -> list[dict]:
    return [h for h in history.get("prirazeni", []) if h["week"] < wid]


def last_week_of(entries: list[dict], **match) -> str | None:
    ws = [h["week"] for h in entries if all(h.get(k) == v for k, v in match.items())]
    return max(ws) if ws else None


def weeks_since(entries: list[dict], monday: dt.date, never: int, **match) -> int:
    last = last_week_of(entries, **match)
    return never if last is None else max(weeks_between(_week_monday(last), monday), 0)


def activities_meeting_this_week(week: dict) -> set[str]:
    mon = dt.date.fromisoformat(week["monday"])
    return {e["activity_id"] for e in week["events"]
            if e["activity_id"] and e["flags"].get("uklid") and not e.get("ignored")
            and section_of(e, mon) == SECTION_WEEK}


def next_person(activity: dict, entries: list[dict], taken_now: list[str]) -> str | None:
    people = [p for p in activity.get("org", []) if p.strip()]
    if not people:
        return None

    def key(i_p):
        i, p = i_p
        if p in taken_now:              # already has a task this week → last resort
            return (2, "", i)
        last = last_week_of(entries, activity=activity["id"], person=p)
        return (0, "", i) if last is None else (1, last, i)

    return sorted(enumerate(people), key=key)[0][1]


# ── main ──────────────────────────────────────────────────────────────────────

def propose(week: dict, activities: list[dict], rules: dict, history: dict) -> dict:
    wid = week["week"]
    monday = dt.date.fromisoformat(week["monday"])
    algo = rules["algoritmus"]
    never = int(algo.get("nikdy_neuklizeno_tydnu", 8))
    max_per = int(algo.get("max_ukolu_na_aktivitu", 1))
    entries = _history_before(history, wid)
    acts = {a["id"]: a for a in activities}
    meeting = activities_meeting_this_week(week)
    overrides = week.get("uklid", {}).get("overrides", {})
    confirmed = week.get("uklid", {}).get("confirmed", False)

    result = {"week": wid, "skip": week_skip_reason(monday, rules), "tasks": [], "table": [],
              "confirmed": confirmed, "warnings": []}

    # Transparency table: every activity's weight and why it may be excluded.
    for a in activities:
        ws = weeks_since(entries, monday, never, activity=a["id"])
        reason = None
        if not a.get("aktivni", True):
            reason = "neaktivní"
        elif not a["flags"].get("uklid"):
            reason = "neuklízí (vypnuto)"
        elif a.get("priority_score", 0) <= 0:
            reason = "skóre 0"
        elif not a.get("prostory"):
            reason = "nemá prostory"
        elif algo.get("jen_aktivity_tohoto_tydne", True) and a["id"] not in meeting:
            reason = "tento týden se neschází"
        result["table"].append({"activity": a, "weeks": ws, "weight": a.get("priority_score", 0) * ws,
                                "excluded": reason, "last": last_week_of(entries, activity=a["id"])})

    if result["skip"]:
        return result

    if confirmed:
        done = [h for h in history.get("prirazeni", []) if h["week"] == wid]
        task_defs = {t["id"]: t for t in rules["tezke_ukoly"]}
        for h in done:
            result["tasks"].append({"task": task_defs.get(h["task"], {"id": h["task"], "nazev": h["task"], "emoji": "•"}),
                                    "activity": acts.get(h["activity"]), "person": h.get("person"),
                                    "due": True, "fallback": False, "overridden": False, "candidates": []})
        return result

    count: dict[str, int] = {}
    people_now: dict[str, list[str]] = {}
    tasks = [t for t in rules["tezke_ukoly"] if t.get("aktivni", True)]

    def candidates_for(task, only_meeting: bool):
        out = []
        for a in activities:
            if not (a.get("aktivni", True) and a["flags"].get("uklid") and a.get("priority_score", 0) > 0):
                continue
            if not set(a.get("prostory", [])) & set(task.get("prostory", [])):
                continue
            if excluded(a["id"], task["id"], monday, rules):
                continue
            if only_meeting and a["id"] not in meeting:
                continue
            out.append(a)
        return out

    plan = []
    for t in tasks:
        since = weeks_since(entries, monday, 10 ** 6, task=t["id"])
        due = since >= int(t.get("kazdych_tydnu", 1) or 1)
        only = algo.get("jen_aktivity_tohoto_tydne", True)
        cands = candidates_for(t, only)
        fallback = False
        if only and not cands:
            cands, fallback = candidates_for(t, False), True
        plan.append((t, due, cands, fallback, since))

    # Manual overrides first (so automatic picks avoid those activities), then the
    # most constrained tasks, so they don't lose their only candidate.
    order = sorted(range(len(plan)),
                   key=lambda i: (not (overrides.get(plan[i][0]["id"]) or {}).get("activity"), len(plan[i][2]), i))
    chosen: dict[int, dict] = {}
    for i in order:
        t, due, cands, fallback, since = plan[i]
        ov = overrides.get(t["id"]) or {}
        row = {"task": t, "due": due, "fallback": fallback, "overridden": False, "person": None,
               "activity": None, "candidates": [],
               "next_in": None if due else int(t.get("kazdych_tydnu", 1)) - since}
        scored = sorted(
            ({"activity": a, "weeks": weeks_since(entries, monday, never, activity=a["id"]),
              "weight": a["priority_score"] * weeks_since(entries, monday, never, activity=a["id"])}
             for a in cands),
            key=lambda c: (-c["weight"], -c["activity"]["priority_score"], c["activity"]["id"]))
        row["candidates"] = scored

        if ov.get("activity") is not None and ov.get("activity") != "":
            if ov["activity"] == "-":
                row.update(overridden=True, due=False)
            else:
                row.update(activity=acts.get(ov["activity"]), overridden=True, due=True)
        elif due and scored:
            free = [c for c in scored if count.get(c["activity"]["id"], 0) < max_per]
            row["activity"] = (free or scored)[0]["activity"]
            if not free:
                result["warnings"].append(f"{t['nazev']}: všechny aktivity už mají úkol, přiřazeno navíc.")
        elif due:
            result["warnings"].append(f"{t['nazev']}: žádná aktivita nepoužívá tyto prostory.")

        if row["activity"] and row["due"]:
            aid = row["activity"]["id"]
            count[aid] = count.get(aid, 0) + 1
            row["person"] = ov.get("person") or next_person(row["activity"], entries, people_now.get(aid, []))
            if row["person"]:
                people_now.setdefault(aid, []).append(row["person"])
            else:
                result["warnings"].append(f"{row['activity']['nazev']}: chybí organizátoři (Nastavení → Aktivity).")
        chosen[i] = row

    result["tasks"] = [chosen[i] for i in range(len(plan))]
    return result


def confirm(proposal: dict, history: dict) -> dict:
    wid = proposal["week"]
    today = dt.date.today().isoformat()
    history["prirazeni"] = [h for h in history["prirazeni"] if h["week"] != wid]
    for r in proposal["tasks"]:
        if r["due"] and r["activity"]:
            history["prirazeni"].append({"week": wid, "task": r["task"]["id"], "activity": r["activity"]["id"],
                                         "person": r["person"], "potvrzeno": today})
    return history


def unconfirm(wid: str, history: dict) -> dict:
    history["prirazeni"] = [h for h in history["prirazeni"] if h["week"] != wid]
    return history


# ── WhatsApp texts ────────────────────────────────────────────────────────────

def _pick(items: list[str], seed: str) -> str:
    if not items:
        return ""
    h = int(hashlib.sha1(seed.encode()).hexdigest(), 16)
    return items[h % len(items)]


def group_message(proposal: dict, rules: dict, stalci: list[dict]) -> str:
    monday = _week_monday(proposal["week"])
    msg = rules["zprava"]
    lines = [f"📢 *ÚKLID – {fmt_range(monday)}*", ""]
    if proposal["skip"]:
        lines += [f"Tento týden se neuklízí ({proposal['skip']}). 🎉"]
        return "\n".join(lines)
    if msg.get("uvod"):
        lines += [msg["uvod"], ""]
    for r in proposal["tasks"]:
        if not (r["due"] and r["activity"]):
            continue
        who = f" ({r['person']})" if r["person"] else ""
        lines.append(f"{r['task'].get('emoji', '•')} *{r['task']['nazev']}* → {r['activity']['nazev']}{who}")
    if stalci:
        lines += ["", "🛠️ *Stálí správci (drobné úkoly):*"]
        lines += [f"• {s['ukol']} → {s['lidi']} ({s['frekvence']})" for s in stalci]
    lines += ["", f"Podrobný lísteček s návodem dostane každý zvlášť. Termín: do neděle {fmt_d(monday + dt.timedelta(6))}"]
    if msg.get("zaver"):
        lines += ["", msg["zaver"]]
    return "\n".join(lines)


def listecky(proposal: dict, rules: dict) -> list[dict]:
    """One personal message per person (several tasks are merged)."""
    if proposal["skip"]:
        return []
    monday = _week_monday(proposal["week"])
    msg = rules["zprava"]
    per: dict[tuple, list[dict]] = {}
    for r in proposal["tasks"]:
        if r["due"] and r["activity"]:
            per.setdefault((r["person"] or "", r["activity"]["id"]), []).append(r)
    out = []
    for (person, _), rows in per.items():
        act = rows[0]["activity"]
        hi = f"Ahoj{', ' + person if person else ''}! 👋"
        lines = [hi, f"Tento týden má *{act['nazev']}* na starosti úklid (do neděle {fmt_d(monday + dt.timedelta(6))}):", ""]
        for r in rows:
            t = r["task"]
            lines.append(f"{t.get('emoji', '•')} *{t['nazev']}*")
            if t.get("pomucky"):
                lines.append(f"🧰 _Pomůcky:_ {t['pomucky']}")
            if t.get("postup"):
                lines.append(f"📝 _Postup:_ {t['postup']}")
            if t.get("zaver"):
                lines.append(f"✅ _Na závěr:_ {t['zaver']}")
            lines.append("")
        seed = proposal["week"] + person + act["id"]
        thanks = _pick(msg.get("podekovani", []), seed)
        joke = _pick(msg.get("vtipy", []), seed + "j")
        if thanks:
            lines.append(thanks)
        if joke:
            lines += ["", f"😄 {joke}"]
        out.append({"person": person or f"({act['nazev']} – doplň organizátora)", "activity": act,
                    "text": "\n".join(lines).strip()})
    return out
