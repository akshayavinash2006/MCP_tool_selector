"""HTTP API behind the React web app (``web/``): run the side-by-side agent demo and
serve evaluation results. Start with ``python -m api``."""

import os

from core.paths import RESULTS

# The demo mutates tool state (notes, tasks, sqlite); keep it away from the eval sandbox.
os.environ.setdefault("TOOLRET_SANDBOX", str(RESULTS / "demo_sandbox"))
