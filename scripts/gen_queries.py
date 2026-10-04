"""Build and check the labelled query set (data/queries.json).

    python -m scripts.gen_queries seed                   # seed set -> queries.json, stratified 30/70 split
    python -m scripts.gen_queries generate --n 40        # LLM-generated candidates -> data/queries_candidates.json
    python -m scripts.gen_queries add-candidates         # append accepted candidates, re-split
    python -m scripts.gen_queries check                  # FR-11 acceptance checks

Verification flags are preserved across re-seeding (matched by query text).
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from typing import Any

from core.data import load_tools, validate_queries
from core.paths import DATA, QUERIES_JSON
from retrieval.text import split_identifier

CANDIDATES_JSON = DATA / "queries_candidates.json"

GEN_PROMPT = """You are writing test requests for an AI assistant used by a university student.
Available tools (tool_id: description):
{tools}

Write {n} realistic user requests. Mix: 60% need exactly one tool, 25% need 2-3 tools, 15% are ambiguous
(several tools would be acceptable). Rules: everyday language; NEVER copy a tool's name or its description
wording; include concrete values (cities, amounts, ids like t_001, repo names) when natural.
Answer with only a JSON list of objects: {{"text": str, "type": "single"|"multi"|"ambiguous", "ground_truth": [tool_id, ...]}}"""


def copies_tool_name(text: str, tool_names: list[str]) -> list[str]:
    """Paraphrase rule: a query must not contain a tool name verbatim (raw or as words)."""
    low = text.lower()
    hits = []
    for name in tool_names:
        words = split_identifier(name)
        if name in low or (len(words.split()) >= 2 and re.search(rf"\b{re.escape(words)}\b", low)):
            hits.append(name)
    return hits


def stratified_split(records: list[dict[str, Any]], dev_frac: float = 0.3, seed: int = 42) -> None:
    rng = random.Random(seed)
    by_type: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_type[r["type"]].append(r)
    for group in by_type.values():
        idx = list(range(len(group)))
        rng.shuffle(idx)
        n_dev = round(len(group) * dev_frac)
        for rank, i in enumerate(idx):
            group[i]["split"] = "dev" if rank < n_dev else "test"


def _existing() -> dict[str, dict[str, Any]]:
    if not QUERIES_JSON.exists():
        return {}
    return {r["text"]: r for r in json.loads(QUERIES_JSON.read_text(encoding="utf-8"))}


def write_queries(records: list[dict[str, Any]], seed: int) -> None:
    old = _existing()
    for i, r in enumerate(records, start=1):
        r["query_id"] = f"q_{i:03d}"
        r["verified"] = bool(old.get(r["text"], {}).get("verified", False))
    stratified_split(records, seed=seed)
    ordered = [{k: r[k] for k in ("query_id", "text", "ground_truth", "type", "split", "verified", "expected_args", "source") if k in r} for r in records]
    QUERIES_JSON.write_text(json.dumps(ordered, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(ordered)} queries -> {QUERIES_JSON}")


def cmd_seed(args) -> None:
    from scripts.corpus_sources.seed_queries import QUERIES

    records = [{"text": t, "ground_truth": gt, "type": ty, "expected_args": ea, "source": "llm_generated"} for t, ty, gt, ea in QUERIES]
    write_queries(records, args.seed)
    cmd_check(args)


def cmd_generate(args) -> None:
    from agents.llm import build_llm
    from core.config import load_config

    tools = load_tools()
    rng = random.Random(args.seed)
    pool = [t for t in tools if t.source in ("custom", "open_source")] + rng.sample([t for t in tools if t.source == "registry"], 30)
    listing = "\n".join(f"{t.tool_id}: {t.description}" for t in pool)
    llm = build_llm(load_config(args.config)["llm"])
    text = llm.complete(GEN_PROMPT.format(tools=listing, n=args.n), max_tokens=4000)
    m = re.search(r"\[.*\]", text, re.S)
    items = json.loads(m.group(0)) if m else []
    ids = {t.tool_id for t in tools}
    names = [t.name for t in tools]
    kept, rejected = [], Counter()
    for it in items:
        gt = [g for g in it.get("ground_truth", []) if g in ids]
        if not gt or it.get("type") not in ("single", "multi", "ambiguous"):
            rejected["bad label"] += 1
            continue
        if copies_tool_name(it["text"], names):
            rejected["copies tool name"] += 1
            continue
        kept.append({"text": it["text"], "type": it["type"], "ground_truth": gt, "expected_args": {}, "source": "llm_generated"})
    CANDIDATES_JSON.write_text(json.dumps(kept, indent=1), encoding="utf-8")
    print(f"kept {len(kept)} candidates -> {CANDIDATES_JSON}; rejected {dict(rejected)}")


def cmd_add_candidates(args) -> None:
    current = json.loads(QUERIES_JSON.read_text(encoding="utf-8"))
    cands = json.loads(CANDIDATES_JSON.read_text(encoding="utf-8"))
    seen = {r["text"] for r in current}
    current += [c for c in cands if c["text"] not in seen]
    write_queries(current, args.seed)


def cmd_check(args) -> None:
    records = json.loads(QUERIES_JSON.read_text(encoding="utf-8"))
    tools = load_tools()
    errors = validate_queries(records, {t.tool_id for t in tools})
    names = [t.name for t in tools]
    for r in records:
        hits = copies_tool_name(r["text"], names)
        if hits:
            errors.append(f"{r['query_id']}: copies tool name(s) {hits}")
    n = len(records)
    types = Counter(r["type"] for r in records)
    splits = Counter(r["split"] for r in records)
    verified = sum(r["verified"] for r in records)
    print(f"{n} queries | types {dict(types)} ({', '.join(f'{k} {v / n:.0%}' for k, v in types.items())})")
    print(f"splits {dict(splits)} | verified {verified}/{n} ({verified / max(n, 1):.0%}; target >= 40%)")
    if not 100 <= n <= 150:
        errors.append(f"query count {n} outside 100-150")
    if errors:
        print("PROBLEMS:\n  " + "\n  ".join(errors))
        raise SystemExit(1)
    print("OK: every query has >= 1 ground-truth tool that exists in the corpus")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    g = sub.add_parser("generate")
    g.add_argument("--n", type=int, default=40)
    g.add_argument("--config", default="_defaults")
    sub.add_parser("add-candidates")
    sub.add_parser("check")
    args = ap.parse_args()
    {"seed": cmd_seed, "generate": cmd_generate, "add-candidates": cmd_add_candidates, "check": cmd_check}[args.cmd](args)


if __name__ == "__main__":
    main()
