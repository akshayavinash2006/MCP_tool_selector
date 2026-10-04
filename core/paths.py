"""Canonical project paths. Everything is relative to the repository root."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONFIGS = ROOT / "configs"
RESULTS = ROOT / "results"
INDEXES = ROOT / "indexes"
CACHE = RESULTS / "cache"

TOOLS_JSON = DATA / "tools.json"
QUERIES_JSON = DATA / "queries.json"
HARD_NEGATIVES_JSON = DATA / "hard_negatives.json"
SCHEMA_DIR = DATA / "schema"


def sandbox_dir() -> Path:
    """Root for all mutable state touched by tools (files, sqlite db, mock mailboxes)."""
    return Path(os.environ.get("TOOLRET_SANDBOX", DATA / "sandbox")).resolve()


def ensure(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
