"""Acceptance checks for the datasets (FR-2, FR-3, FR-11).

    python -m scripts.validate_data
"""

from __future__ import annotations

import json
from collections import Counter

from core.data import validate_queries, validate_tools
from core.paths import HARD_NEGATIVES_JSON, QUERIES_JSON, TOOLS_JSON


def main() -> None:
    tools = json.loads(TOOLS_JSON.read_text(encoding="utf-8"))
    queries = json.loads(QUERIES_JSON.read_text(encoding="utf-8"))
    pairs = json.loads(HARD_NEGATIVES_JSON.read_text(encoding="utf-8"))
    ids = {t["tool_id"] for t in tools}
    problems = validate_tools(tools) + validate_queries(queries, ids)
    problems += [f"hard-negative pair references unknown tool: {p}" for p in pairs if p["tool_a"] not in ids or p["tool_b"] not in ids]
    if len(pairs) < 20:
        problems.append(f"only {len(pairs)} confusable pairs (need >= 20)")
    expanded = sum(bool(t["synthetic_queries"]) for t in tools)
    print(f"tools: {len(tools)} {dict(Counter(t['source'] for t in tools))}; with expansion queries: {expanded}")
    print(f"queries: {len(queries)} {dict(Counter(q['type'] for q in queries))} {dict(Counter(q['split'] for q in queries))}")
    print(f"confusable pairs: {len(pairs)} {dict(Counter(p['kind'] for p in pairs))}")
    if problems:
        print("PROBLEMS:\n  " + "\n  ".join(problems))
        raise SystemExit(1)
    print("OK: schema validation passes for all records; no duplicate tool_id; all ground truth exists")


if __name__ == "__main__":
    main()
