"""Assemble data/tools.json (500 tools) and data/hard_negatives.json.

Sources, in order:
  1. custom FastMCP servers           (introspected in-process; executable)
  2. open-source MCP server ports     (introspected; executable, sandboxed/mocked)
  3. registry / ToolBench-style APIs  (definitions only)
  4. synthetic distractors            (hand-made hard negatives + seeded templates,
                                       or LLM-generated with --distractors llm)

Existing ``synthetic_queries`` in tools.json are preserved across rebuilds.

    python -m scripts.build_corpus --target 500
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import Counter
from typing import Any

from core.data import validate_tools
from core.paths import HARD_NEGATIVES_JSON, TOOLS_JSON
from scripts.corpus_sources.dsl import params_to_schema
from scripts.corpus_sources.registry_tools import REGISTRY
from scripts.corpus_sources.synthetic import (
    HARD_NEGATIVES,
    REAL_CONFUSABLE_PAIRS,
    generate_llm_distractors,
    generate_template_distractors,
    hard_negative_records,
)
from servers.catalog import SERVERS, load_fastmcp


def clean_schema(node: Any) -> Any:
    """Drop pydantic noise (titles) and collapse Optional[X] into X so schemas stay compact."""
    if isinstance(node, dict):
        # pydantic's "title" annotations are strings; a *parameter* named title is a dict
        out = {k: clean_schema(v) for k, v in node.items() if not (k == "title" and isinstance(v, str))}
        any_of = out.get("anyOf")
        if isinstance(any_of, list):
            non_null = [s for s in any_of if s.get("type") != "null"]
            if len(non_null) == 1 and len(non_null) < len(any_of):
                out.pop("anyOf")
                out = {**non_null[0], **out}
        return out
    if isinstance(node, list):
        return [clean_schema(v) for v in node]
    return node


async def executable_tools() -> list[dict[str, Any]]:
    records = []
    for prefix, spec in SERVERS.items():
        server = load_fastmcp(prefix)
        for tool in await server.list_tools():
            schema = clean_schema(tool.inputSchema)
            schema.setdefault("properties", {})
            records.append({
                "tool_id": f"{prefix}.{tool.name}",
                "name": tool.name,
                "server": spec.server_name,
                "source": spec.source,
                "description": " ".join((tool.description or "").split()),
                "input_schema": schema,
                "tags": list(spec.tags),
                "is_mock": spec.is_mock,
                "synthetic_queries": [],
            })
    return records


def registry_tools() -> list[dict[str, Any]]:
    records = []
    for (server, prefix, tags), tools in REGISTRY.items():
        for name, desc, params in tools:
            records.append({
                "tool_id": f"{prefix}.{name}", "name": name, "server": server, "source": "registry",
                "description": desc, "input_schema": params_to_schema(params), "tags": list(tags),
                "is_mock": True, "synthetic_queries": [],
            })
    return records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", type=int, default=500)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--distractors", choices=["template", "llm"], default="template")
    ap.add_argument("--llm-config", default="_defaults", help="config whose llm section is used with --distractors llm")
    args = ap.parse_args()

    records = asyncio.run(executable_tools()) + registry_tools() + hard_negative_records()
    ids = {r["tool_id"] for r in records}
    remaining = args.target - len(records)
    if remaining < 0:
        raise SystemExit(f"target {args.target} is smaller than the {len(records)} real tools")
    if args.distractors == "llm" and remaining:
        from agents.llm import build_llm
        from core.config import load_config

        llm = build_llm(load_config(args.llm_config)["llm"])
        seeds = [r for r in records if r["source"] in ("custom", "open_source", "registry")]
        extra = generate_llm_distractors(llm, seeds, remaining, set(ids))
        records += extra
        ids |= {r["tool_id"] for r in extra}
        remaining -= len(extra)
    records += generate_template_distractors(remaining, seed=args.seed, exclude_ids=ids)

    # keep previously generated expansions
    if TOOLS_JSON.exists():
        old = {r["tool_id"]: r.get("synthetic_queries", []) for r in json.loads(TOOLS_JSON.read_text(encoding="utf-8"))}
        for r in records:
            r["synthetic_queries"] = old.get(r["tool_id"], [])

    errors = validate_tools(records)
    if errors:
        raise SystemExit("corpus invalid:\n" + "\n".join(errors[:50]))

    pairs = [{"tool_a": a, "tool_b": b, "kind": "real", "why": why} for a, b, why in REAL_CONFUSABLE_PAIRS]
    pairs += [{"tool_a": partner, "tool_b": f"{prefix}.{name}", "kind": "synthetic", "why": why}
              for _s, prefix, name, _d, _p, partner, why in HARD_NEGATIVES]
    all_ids = {r["tool_id"] for r in records}
    missing = [p for p in pairs if p["tool_a"] not in all_ids or p["tool_b"] not in all_ids]
    if missing:
        raise SystemExit(f"hard-negative pairs reference unknown tools: {missing}")

    TOOLS_JSON.write_text(json.dumps(records, indent=1, ensure_ascii=False), encoding="utf-8")
    HARD_NEGATIVES_JSON.write_text(json.dumps(pairs, indent=1), encoding="utf-8")
    print(f"wrote {len(records)} tools -> {TOOLS_JSON}")
    print("  by source:", dict(Counter(r["source"] for r in records)))
    print(f"wrote {len(pairs)} confusable pairs -> {HARD_NEGATIVES_JSON}")


if __name__ == "__main__":
    main()
