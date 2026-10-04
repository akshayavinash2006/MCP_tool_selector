"""Retrieval-only evaluation (no LLM): every query x tool count, metrics at every k."""

from __future__ import annotations

import json
import time
from typing import Any

import numpy as np
import pandas as pd

from core.data import Query, Tool
from core.paths import RESULTS
from eval.metrics import retrieval_metrics
from eval.subsets import global_order, subset_for_query
from retrieval.pipeline import RetrievalPipeline

THRESHOLDS_JSON = RESULTS / "tuned_thresholds.json"


def evaluate_retrieval(cfg: dict[str, Any], tools: list[Tool], queries: list[Query], tool_counts: list[int],
                       ks: list[int], tracker=None, llm=None, pipeline: RetrievalPipeline | None = None) -> pd.DataFrame:
    pipeline = pipeline or RetrievalPipeline(cfg["retrieval"], tools, llm=llm)
    order = global_order([t.tool_id for t in tools], cfg.get("eval", {}).get("subset_seed", 1234))
    depth = max(ks)
    rows = []
    for n in tool_counts:
        for q in queries:
            ids = subset_for_query(q.ground_truth, n, order)
            pipe = pipeline if n >= len(tools) else pipeline.restrict(ids)
            t0 = time.perf_counter()
            res = pipe.rank(q.text, depth=depth)
            wall = (time.perf_counter() - t0) * 1000
            retrieved = res.ids
            m = retrieval_metrics(retrieved, q.ground_truth, ks, q.match_any)
            row = {
                "config_name": cfg["name"], "tool_count": n, "query_id": q.query_id, "type": q.type, "split": q.split,
                "ground_truth": q.ground_truth, "retrieved_tools": retrieved[:depth],
                "top1": retrieved[0] if retrieved else None, "confidence": res.confidence,
                "fallback_used": res.fallback_used, "reformulated": res.reformulated, "subqueries": res.subqueries,
                "latency_ms_retrieval": res.timings_ms.get("retrieval_ms", wall), "latency_ms_wall": wall,
                "latency_ms_rerank": res.timings_ms.get("rerank_ms", 0.0),
                **{k.replace("@", "_at_"): v for k, v in m.items()},
            }
            rows.append(row)
            if tracker:
                tracker.log_row({**row, "recall_at_k": m.get("recall@5"), "rr": m["rr"], "ndcg_at_k": m.get("ndcg@5")})
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame, ks: list[int]) -> pd.DataFrame:
    metric_cols = ["rr"] + [f"{m}_at_{k}" for k in ks for m in ("recall", "ndcg")]
    agg = df.groupby("tool_count")[metric_cols].mean()
    agg = agg.rename(columns={"rr": "mrr"})
    multi = df[df["type"] == "multi"]
    for k in ks:
        agg[f"full_coverage_at_{k}"] = multi.groupby("tool_count")[f"coverage_at_{k}"].mean()
    agg["latency_p50_ms"] = df.groupby("tool_count")["latency_ms_retrieval"].median()
    agg["latency_p95_ms"] = df.groupby("tool_count")["latency_ms_retrieval"].quantile(0.95)
    agg["rerank_p50_ms"] = df.groupby("tool_count")["latency_ms_rerank"].median()
    agg["fallback_rate"] = df.groupby("tool_count")["fallback_used"].mean()
    agg["n_queries"] = df.groupby("tool_count")["query_id"].count()
    return agg.reset_index()


def per_type(df: pd.DataFrame, k: int = 5) -> pd.DataFrame:
    return df.groupby(["tool_count", "type"])[f"recall_at_{k}"].mean().unstack().reset_index()


# --------------------------------------------------------------------------- fallback threshold (dev only)
def tune_fallback_threshold(cfg: dict[str, Any], tools: list[Tool], dev: list[Query], k: int = 5, llm=None) -> float:
    """Pick the confidence threshold that maximises dev Recall@k when queries below it
    are reformulated and retried. Uses the full corpus (N = 500)."""
    pipe = RetrievalPipeline({**cfg["retrieval"], "fallback": {**cfg["retrieval"].get("fallback", {}), "enabled": False}}, tools, llm=llm)
    confs, base, retry = [], [], []
    for q in dev:
        r1 = pipe.search(q.text, k=10)
        q2 = pipe.reformulate(q.text)
        r2 = pipe._merge(q.text, [r1, pipe._search_once(q2, 20)], 20)
        confs.append(r1.confidence)
        base.append(retrieval_metrics(r1.ids, q.ground_truth, [k], q.match_any)[f"recall@{k}"])
        retry.append(retrieval_metrics(r2.ids[: 2 * k], q.ground_truth, [k], q.match_any)[f"recall@{k}"])
    confs_a, base_a, retry_a = map(np.array, (confs, base, retry))
    candidates = [float("-inf")] + sorted(set(confs))
    best_t, best_score = float("-inf"), base_a.mean()
    for t in candidates:
        score = np.where(confs_a < t, retry_a, base_a).mean()
        if score > best_score + 1e-9:
            best_t, best_score = t, score
    return best_t if np.isfinite(best_t) else float(min(confs) - 1.0)


def resolve_threshold(cfg: dict[str, Any], tools: list[Tool], dev: list[Query], llm=None) -> dict[str, Any]:
    fb = cfg["retrieval"].get("fallback", {}) or {}
    if not fb.get("enabled") or fb.get("threshold") != "auto":
        return cfg
    tuned = json.loads(THRESHOLDS_JSON.read_text()) if THRESHOLDS_JSON.exists() else {}
    if cfg["name"] not in tuned:
        tuned[cfg["name"]] = tune_fallback_threshold(cfg, tools, dev, llm=llm)
        THRESHOLDS_JSON.parent.mkdir(parents=True, exist_ok=True)
        THRESHOLDS_JSON.write_text(json.dumps(tuned, indent=2))
        print(f"[fallback] tuned threshold for {cfg['name']} on dev: {tuned[cfg['name']]:.4f}")
    cfg["retrieval"]["fallback"]["threshold"] = tuned[cfg["name"]]
    return cfg
