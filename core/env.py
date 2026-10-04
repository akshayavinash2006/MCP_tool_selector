"""Minimal ``.env`` loader (no python-dotenv dependency). Existing env vars win."""

from __future__ import annotations

import os
from pathlib import Path

from core.paths import ROOT

_loaded = False


def load_dotenv(path: Path = ROOT / ".env") -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))
