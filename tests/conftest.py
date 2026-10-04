import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    """Isolated sandbox with fresh seed state for server tests."""
    monkeypatch.setenv("TOOLRET_SANDBOX", str(tmp_path))
    from servers.state import reset_all

    reset_all()
    return tmp_path
