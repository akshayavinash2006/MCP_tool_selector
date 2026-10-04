"""Search the 500-tool corpus from the command line.

    python -m scripts.search "what's the weather in Bengaluru tomorrow" --method bm25
    python -m scripts.search "..." --method dense --model bge
    python -m scripts.search "..." --method dense --model e5
    python -m scripts.search "..." --method hybrid --rerank          # rerank latency printed separately
    python -m scripts.search "..." --config hybrid_rerank_expansion  # any experiment config
"""

from __future__ import annotations

import argparse

from core.config import load_config
from core.data import load_tools
from retrieval.pipeline import RetrievalPipeline
from retrieval.text import short_description


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query")
    ap.add_argument("--method", choices=["bm25", "dense", "hybrid"], default="hybrid")
    ap.add_argument("--model", nargs="+", default=["bge"], help="dense model(s): bge, e5 or a HF id")
    ap.add_argument("--rerank", action="store_true")
    ap.add_argument("--expansion", action="store_true")
    ap.add_argument("--decompose", action="store_true")
    ap.add_argument("--config", help="use an experiment config instead of the flags above")
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--device", default="auto")
    args = ap.parse_args()

    if args.config:
        rcfg = load_config(args.config)["retrieval"]
    else:
        rcfg = load_config("_defaults")["retrieval"]
        rcfg["rankers"] = {"bm25": ["bm25"], "dense": ["dense"], "hybrid": ["bm25", "dense"]}[args.method]
        rcfg["dense"]["models"] = args.model
        rcfg["rerank"]["enabled"] = args.rerank
        rcfg["expansion"]["enabled"] = args.expansion
        rcfg["decompose"]["enabled"] = args.decompose
    rcfg["device"] = args.device
    tools = load_tools()
    by_id = {t.tool_id: t for t in tools}
    pipe = RetrievalPipeline(rcfg, tools)
    pipe.search(args.query + " ", k=args.k)  # warm-up: exclude model loading from the timing
    res = pipe.search(args.query, k=args.k)
    if res.subqueries:
        print("subqueries:", res.subqueries)
    for i, r in enumerate(res.results, start=1):
        comps = "  ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in r.components.items())
        print(f"{i:>2}. {r.tool_id:<42} score={r.score:.4f}  {comps}")
        print(f"      {short_description(by_id[r.tool_id].description, 20)}")
    t = res.timings_ms
    print("latency (ms): " + ", ".join(f"{k}={v:.1f}" for k, v in t.items()))


if __name__ == "__main__":
    main()
