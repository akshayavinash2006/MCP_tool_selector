"""Tune retrieval hyper-parameters on the DEV split only (the test split is never used).

    python -m scripts.tune_dev

Reports: best dense model (bge vs e5) for hybrid_rrf, RRF constant k in {10, 30, 60, 100},
candidates per ranker in {20, 50, 100}, rerank depth, and the fallback threshold.
Writes results/tuning.json. Apply the winners by editing the configs (defaults follow the PRD).
"""

from __future__ import annotations

import copy
import json

from core.config import load_config
from core.data import load_queries, load_tools
from core.paths import RESULTS
from eval.retrieval_eval import evaluate_retrieval, tune_fallback_threshold
from retrieval.pipeline import RetrievalPipeline


def dev_recall(cfg, tools, dev, n=500, reranker=None) -> float:
    pipe = RetrievalPipeline(cfg["retrieval"], tools, reranker=reranker)
    return float(evaluate_retrieval(cfg, tools, dev, [n], [5], pipeline=pipe)["recall_at_5"].mean())


def main() -> None:
    tools = load_tools()
    dev = load_queries(split="dev")
    out: dict = {"split": "dev", "n_queries": len(dev)}

    dense = {m: dev_recall(load_config(f"dense_{m}"), tools, dev) for m in ("bge", "e5")}
    out["dense_recall_at_5"] = dense
    best = max(dense, key=dense.get)
    out["best_dense"] = best
    print(f"dense Recall@5 on dev: {dense} -> best {best}")

    base = load_config("hybrid_rrf")
    base["retrieval"]["dense"]["models"] = [best]

    # FR-6 acceptance: the fused ranking differs from both of its inputs
    hyb = RetrievalPipeline(base["retrieval"], tools)
    bm25_r, dense_r = hyb.retrievers
    differs = 0
    for q in dev:
        fused = hyb.search(q.text, k=5).ids
        if fused != [t for t, _ in bm25_r.search(q.text, 5)] and fused != [t for t, _ in dense_r.search(q.text, 5)]:
            differs += 1
    out["fused_differs_from_both_inputs"] = differs / len(dev)
    print(f"fused top-5 differs from both BM25 and dense top-5 on {differs}/{len(dev)} dev queries")

    grid = {}
    for k in (10, 30, 60, 100):
        for cand in (20, 50, 100):
            cfg = copy.deepcopy(base)
            cfg["retrieval"]["fusion"].update(k=k, candidates=cand)
            grid[f"k={k},candidates={cand}"] = dev_recall(cfg, tools, dev)
    out["rrf_grid_recall_at_5"] = grid
    print("RRF grid:", json.dumps(grid, indent=1))

    rr = load_config("hybrid_rerank")
    rr["retrieval"]["dense"]["models"] = [best]
    reranker = None
    depth = {}
    for top_n in (10, 20, 30, 50):
        cfg = copy.deepcopy(rr)
        cfg["retrieval"]["rerank"]["top_n"] = top_n
        pipe = RetrievalPipeline(cfg["retrieval"], tools, reranker=reranker)
        reranker = pipe.reranker
        depth[top_n] = float(evaluate_retrieval(cfg, tools, dev, [500], [5], pipeline=pipe)["recall_at_5"].mean())
    out["rerank_depth_recall_at_5"] = depth
    print("rerank depth:", depth)

    fb = load_config("hybrid_rerank_expansion_fallback")
    out["fallback_threshold"] = tune_fallback_threshold(fb, tools, dev)
    print("fallback threshold:", out["fallback_threshold"])

    (RESULTS / "tuning.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"-> {RESULTS / 'tuning.json'}")


if __name__ == "__main__":
    main()
