"""File-backed state for the executable servers.

State lives in ``$TOOLRET_SANDBOX/state/<name>.json`` and is re-read on every call, so
several server processes (and the evaluation harness, which resets state between
queries) always agree. ``reset_all()`` restores the seed data in ``servers/seed``.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from core.paths import sandbox_dir

SEED_DIR = Path(__file__).parent / "seed"


def state_dir() -> Path:
    d = sandbox_dir() / "state"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load(name: str) -> Any:
    path = state_dir() / f"{name}.json"
    if not path.exists():
        seed = SEED_DIR / f"{name}.json"
        data = json.loads(seed.read_text(encoding="utf-8")) if seed.exists() else {}
        save(name, data)
        return copy.deepcopy(data)
    return json.loads(path.read_text(encoding="utf-8"))


def save(name: str, data: Any) -> None:
    path = state_dir() / f"{name}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def reset_all() -> None:
    """Restore seed state for every server (files, sqlite db and JSON stores)."""
    root = sandbox_dir()
    if (root / "state").exists():
        shutil.rmtree(root / "state")
    from servers.opensource import filesystem, sqlite

    filesystem.reset_sandbox()
    sqlite.reset_db()


def today() -> dt.date:
    """Reference date. Fixed via TOOLRET_TODAY so evaluation runs are reproducible."""
    raw = os.environ.get("TOOLRET_TODAY", "2026-09-29")
    return dt.date.fromisoformat(raw)


WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def parse_day(value: str | None) -> str:
    """Normalise 'Mon', 'monday', 'today', 'tomorrow' or an ISO date to a weekday name."""
    if not value:
        return WEEKDAYS[today().weekday()]
    v = value.strip().lower()
    if v in ("today", "tonight"):
        return WEEKDAYS[today().weekday()]
    if v == "tomorrow":
        return WEEKDAYS[(today().weekday() + 1) % 7]
    for day in WEEKDAYS:
        if day.startswith(v[:3]) and len(v) >= 3:
            return day
    try:
        return WEEKDAYS[dt.date.fromisoformat(v[:10]).weekday()]
    except ValueError:
        raise ValueError(f"unrecognised day: {value!r}") from None


def parse_date(value: str | None) -> str | None:
    """Lenient date parser returning ISO format: ISO dates, today/tomorrow/tonight,
    weekday names (next occurrence), 'in N days', 'next week', 'end of week'."""
    if value is None or str(value).strip() == "":
        return None
    v = str(value).strip().lower()
    base = today()
    if re.match(r"^\d{4}-\d{2}-\d{2}", v):
        return v[:10]
    if v in ("today", "tonight", "now", "this evening"):
        return base.isoformat()
    if v in ("tomorrow", "tomorrow morning", "tomorrow evening"):
        return (base + dt.timedelta(days=1)).isoformat()
    m = re.match(r"in (\d+) days?", v)
    if m:
        return (base + dt.timedelta(days=int(m.group(1)))).isoformat()
    if v in ("next week",):
        return (base + dt.timedelta(days=7)).isoformat()
    if v in ("end of week", "this weekend", "weekend"):
        return (base + dt.timedelta(days=(5 - base.weekday()) % 7)).isoformat()
    for i, day in enumerate(WEEKDAYS):
        if v.replace("next ", "").replace("this ", "").startswith(day[:3]):
            delta = (i - base.weekday()) % 7 or 7
            return (base + dt.timedelta(days=delta)).isoformat()
    return str(value)  # keep free-form text rather than failing
