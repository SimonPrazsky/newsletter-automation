"""
Recognise which activity a calendar event belongs to, even when the title
isn't exact ("Útes – spolčo", "UTES!", "Tančírna v Družinské #3").

Score = length of the longest matching keyword (more specific wins)
      + bonus when the event is on the activity's usual weekday.
Exact learned aliases (titles the user once assigned by hand) always win.
"""

from __future__ import annotations

import datetime as dt
import re
import unicodedata

WEEKDAY_BONUS = 3


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\w\s]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _kw_hit(kw: str, title_n: str) -> bool:
    kw_n = normalize(kw)
    # keyword must start at a word boundary ("bar" matches "barmani", not "rebarbora")
    return bool(kw_n) and re.search(rf"(?:^|\s){re.escape(kw_n)}", title_n) is not None


def is_ignored(title: str, ignore_keywords: list[str]) -> bool:
    t = normalize(title)
    return any(_kw_hit(k, t) for k in ignore_keywords)


def match_activity(title: str, iso_date: str, activities: list[dict]) -> tuple[dict | None, int]:
    """Return (best activity or None, score)."""
    t = normalize(title)
    try:
        wd = dt.date.fromisoformat(iso_date).weekday()
    except ValueError:
        wd = None
    best, best_score = None, 0
    for a in activities:
        if not a.get("aktivni", True):
            continue
        if any(normalize(al) == t for al in a.get("aliasy", [])):
            return a, 1000
        hits = [len(normalize(k)) for k in a.get("keywords", []) + [a["nazev"], a.get("title", "")]
                if _kw_hit(k, t)]
        if not hits:
            continue
        score = max(hits) + (WEEKDAY_BONUS if wd is not None and a.get("weekday") == wd else 0)
        if score > best_score:
            best, best_score = a, score
    return best, best_score
