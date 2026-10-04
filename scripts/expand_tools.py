"""Tool-description expansion (FR-13): write 3-5 synthetic queries into every tool record.

    python -m scripts.expand_tools                           # LLM from configs/_defaults.yaml
    python -m scripts.expand_tools --llm-config llm_ollama
    python -m scripts.expand_tools --method template         # offline, deterministic fallback
    python -m scripts.expand_tools --only-missing

Expansion is indexed only when a config sets retrieval.expansion.enabled: true.
The queries are generated from tool metadata only, never from data/queries.json.
"""

from __future__ import annotations

import argparse
import json
import time

from core.config import load_config
from core.data import Tool
from core.paths import TOOLS_JSON
from retrieval.expand import llm_expand_batch, template_expand


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--method", choices=["llm", "template"], default="llm")
    ap.add_argument("--llm-config", default="_defaults")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--only-missing", action="store_true")
    args = ap.parse_args()

    records = json.loads(TOOLS_JSON.read_text(encoding="utf-8"))
    llm = None
    if args.method == "llm":
        from agents.llm import build_llm

        llm = build_llm(load_config(args.llm_config)["llm"])
    todo = [i for i, r in enumerate(records) if not (args.only_missing and r.get("synthetic_queries"))]
    t0 = time.time()
    for start in range(0, len(todo), args.batch_size):
        idx = todo[start : start + args.batch_size]
        tools = [Tool(**records[i]) for i in idx]
        outs = llm_expand_batch(llm, tools, args.n) if llm else [template_expand(t, args.n) for t in tools]
        for i, qs in zip(idx, outs):
            records[i]["synthetic_queries"] = qs
        TOOLS_JSON.write_text(json.dumps(records, indent=1, ensure_ascii=False), encoding="utf-8")
        last = records[idx[-1]]
        print(f"  {start + len(idx)}/{len(todo)} ({time.time() - t0:.0f}s)  e.g. {last['tool_id']}: {last['synthetic_queries'][0]!r}", flush=True)
    print(f"expanded {len(todo)} tools in {time.time() - t0:.0f}s -> {TOOLS_JSON}")


if __name__ == "__main__":
    main()
