"""
Persistence: all data lives in JSON files under ``data/`` next to the code.

Paths are resolved relative to this repository (never to the current working
directory), and every write is atomic (temp file + rename), so a crash in the
middle of a save can't leave a half-written file.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("VKH_DATA_DIR", BASE_DIR / "data"))
WEEKS_DIR = DATA_DIR / "weeks"

SETTINGS_FILE = DATA_DIR / "settings.json"
ACTIVITIES_FILE = DATA_DIR / "activities_db.json"
CLEANING_RULES_FILE = DATA_DIR / "cleaning_rules.json"
CLEANING_HISTORY_FILE = DATA_DIR / "cleaning_history.json"
CALENDAR_CACHE_FILE = DATA_DIR / "calendar_cache.ics"


def set_data_dir(path: Path) -> None:
    """Point the storage layer at another directory (used by tests)."""
    global DATA_DIR, WEEKS_DIR, SETTINGS_FILE, ACTIVITIES_FILE
    global CLEANING_RULES_FILE, CLEANING_HISTORY_FILE, CALENDAR_CACHE_FILE
    DATA_DIR = Path(path)
    WEEKS_DIR = DATA_DIR / "weeks"
    SETTINGS_FILE = DATA_DIR / "settings.json"
    ACTIVITIES_FILE = DATA_DIR / "activities_db.json"
    CLEANING_RULES_FILE = DATA_DIR / "cleaning_rules.json"
    CLEANING_HISTORY_FILE = DATA_DIR / "cleaning_history.json"
    CALENDAR_CACHE_FILE = DATA_DIR / "calendar_cache.ics"


def read_json(path: Path, default: Any) -> Any:
    """Read JSON; return a deep copy of ``default`` when the file doesn't exist."""
    path = Path(path)
    if not path.exists():
        return copy.deepcopy(default)
    return json.loads(path.read_text("utf-8"))


def write_json(path: Path, data: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def deep_merge(defaults: dict, data: dict) -> dict:
    """Return ``defaults`` overlaid with ``data`` (dicts merged recursively)."""
    out = copy.deepcopy(defaults)
    for k, v in (data or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out
