"""Run experiments. Every run is logged (config, per-query rows, metrics, commit hash).

    python -m scripts.run_eval --config hybrid_rerank --stage retrieval
    python -m scripts.run_eval --config baseline_all --stage agent --tool-counts 10 50
    python -m scripts.run_eval --suite retrieval            # every retrieval config x {10..500}
    python -m scripts.run_eval --suite full                 # everything + report (one command)
    python -m scripts.run_eval --suite full --skip-agent    # everything that needs no LLM
    python -m scripts.run_eval --stage report               # rebuild tables & plots from logs

Stages:
    retrieval     Recall@k / MRR / NDCG@k / coverage per tool count (no LLM)
    tokens        tool-context prompt size, baseline vs retrieval (no LLM)
    rerank_sweep  latency vs Recall@5 for rerank depth 0/10/20/30/50 at 500 tools
    latency       search_tools latency NFR at 500 tools (CPU, and GPU if present)
    agent         end-to-end agent (baseline_all or a retrieval config)
    report        tables + figures + success-target check -> results/REPORT.md
Tuning (RRF k, dense model, fallback threshold) uses the dev split only: see scripts/tune_dev.py.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import os
import statistics
import time
from typing import Any

import yaml

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

from core.config import load_config  # noqa: E402
from core.data import load_queries, load_tools  # noqa: E402
from core.paths import CONFIGS, RESULTS, ensure  # noqa: E402
from core.seeding import set_seed  # noqa: E402
from core.tracking import Tracker  # noqa: E402


def prepare(name: str, args) -> tuple[dict[str, Any], list[str]]:
    overrides = list(args.set)
    cfg = load_config(name, overrides)
    if args.llm_config:
        llm_cfg = load_config(args.llm_config)
        cfg["llm"], cfg["tokens"] = llm_cfg["llm"], llm_cfg.get("tokens", cfg.get("tokens"))
    if args.tracking:
        cfg["tracking"] = {"backend": args.tracking}
    cfg["_config_ref"] = name
    return cfg, overrides


def tool_counts(cfg, args) -> list[int]:
    return args.tool_counts or cfg.get("eval", {}).get("tool_counts", [10, 50, 100, 200, 500])


def queries_for(cfg, args):
    qs = load_queries(split=args.split or cfg.get("eval", {}).get("split", "test"))
    return qs[: args.limit] if args.limit else qs


def run_retrieval(name: str, args, tools) -> None:
    from eval.retrieval_eval import evaluate_retrieval, resolve_threshold, summarize

    cfg, _ = prepare(name, args)
    set_seed(cfg.get("seed", 0))
    cfg = resolve_threshold(cfg, tools, load_queries(split="dev"))
    ks = cfg.get("eval", {}).get("ks", [1, 3, 5, 10])
    with Tracker(cfg, "retrieval") as tr:
        t0 = time.time()
        df = evaluate_retrieval(cfg, tools, queries_for(cfg, args), tool_counts(cfg, args), ks, tracker=tr)
        summ = summarize(df, ks)
        for _, r in summ.iterrows():
            tr.log_metrics({k: v for k, v in r.items() if k != "tool_count"}, step=int(r["tool_count"]))
        print(f"\n== {name} (retrieval, {len(df)} rows, {time.time() - t0:.0f}s)")
        print(summ[["tool_count", "recall_at_1", "recall_at_5", "mrr", "ndcg_at_5", "full_coverage_at_5", "latency_p50_ms"]].to_string(index=False))


def run_tokens(name: str, args, tools) -> None:
    from eval.token_eval import evaluate_tokens, summarize_tokens
    from retrieval.pipeline import RetrievalPipeline

    cfg, _ = prepare(name, args)
    pipeline = RetrievalPipeline(cfg["retrieval"], tools)
    with Tracker(cfg, "tokens") as tr:
        df = evaluate_tokens(cfg, tools, queries_for(cfg, args), tool_counts(cfg, args), pipeline)
        for row in df.to_dict("records"):
            tr.log_row(row)
        s = summarize_tokens(df)
        for _, r in s.iterrows():
            tr.log_metrics({k: v for k, v in r.items() if k != "tool_count"}, step=int(r["tool_count"]))
        print(f"\n== tokens ({cfg['tokens']['tokenizer']})\n" + s.to_string(index=False))


def run_rerank_sweep(name: str, args, tools) -> None:
    from eval.retrieval_eval import evaluate_retrieval
    from retrieval.pipeline import RetrievalPipeline

    base, _ = prepare(name, args)
    n = max(tool_counts(base, args))
    print(f"\n== rerank sweep on {name} at {n} tools")
    shared = None
    for top_n in [0, 10, 20, 30, 50]:
        cfg = copy.deepcopy(base)
        cfg["name"] = f"rerank_top{top_n:02d}"
        cfg["retrieval"]["rerank"] = {**cfg["retrieval"].get("rerank", {}), "enabled": top_n > 0, "top_n": top_n}
        pipe = RetrievalPipeline(cfg["retrieval"], tools, reranker=shared)
        shared = pipe.reranker or shared
        qs = queries_for(cfg, args)
        for q in qs[:5]:  # warm-up so model loading is not timed
            pipe.search(q.text, k=5)
        with Tracker(cfg, "rerank_sweep") as tr:
            df = evaluate_retrieval(cfg, tools, qs, [n], [1, 3, 5, 10], pipeline=pipe)
            for row in df.assign(rerank_top_n=top_n).to_dict("records"):
                tr.log_row(row)
            print(f"  top_n={top_n:>2}: Recall@5={df.recall_at_5.mean():.3f}  p50={df.latency_ms_retrieval.median():.1f} ms")


def run_latency(name: str, args, tools) -> None:
    """NFR: search_tools < 100 ms without rerank and < 500 ms with rerank (top-30), 500 tools."""
    import torch

    from retrieval import dense, rerank
    from retrieval.pipeline import RetrievalPipeline

    devices = ["cpu"] + (["cuda"] if torch.cuda.is_available() else [])
    qs = queries_for(load_config(name), args)
    for cfg_name, budget in (("hybrid_rrf", 100.0), ("hybrid_rerank", 500.0)):
        for device in devices:
            cfg, _ = prepare(cfg_name, args)
            cfg["retrieval"]["device"] = device
            cfg["name"] = f"{cfg_name}_{device}"
            pipe = RetrievalPipeline(cfg["retrieval"], tools)
            for q in qs[:5]:
                pipe.search(q.text + " warmup", k=5)
            lat = []
            with Tracker(cfg, "latency") as tr:
                for q in qs:
                    fresh = f"{q.text} "  # bypass query-embedding and rerank caches
                    for store in dense._STORES.values():
                        store._queries.pop(fresh, None)
                    if pipe.reranker is not None:
                        pipe.reranker._cache.clear()
                    t0 = time.perf_counter()
                    pipe.search(fresh, k=5)
                    ms = (time.perf_counter() - t0) * 1000
                    lat.append(ms)
                    tr.log_row({"query_id": q.query_id, "latency_ms": ms, "device": device, "budget_ms": budget})
            p95 = statistics.quantiles(lat, n=20)[-1]
            print(f"  {cfg_name:<14} {device:<5} p50={statistics.median(lat):6.1f} ms  p95={p95:6.1f} ms  budget {budget:.0f} ms  {'OK' if p95 < budget else 'OVER'}")
            del pipe
            rerank._MODELS.clear()


def run_agent(name: str, args, tools) -> None:
    from agents.llm import build_llm
    from eval.agent_eval import evaluate_agent, summarize_agent
    from eval.retrieval_eval import resolve_threshold

    cfg, overrides = prepare(name, args)
    set_seed(cfg.get("seed", 0))
    if cfg.get("agent", {}).get("mode") != "baseline":
        cfg = resolve_threshold(cfg, tools, load_queries(split="dev"))
        th = cfg["retrieval"].get("fallback", {}).get("threshold")
        if isinstance(th, (int, float)):
            overrides = overrides + [f"retrieval.fallback.threshold={th}"]
    os.environ.setdefault("TOOLRET_SANDBOX", str(ensure(RESULTS / "sandbox")))
    if cfg["llm"].get("provider") == "hf_local" and cfg["retrieval"].get("device", "auto") == "auto":
        # an 8 GB GPU cannot hold the LLM plus the embedding/rerank models; on Windows the
        # driver silently spills to system RAM and generation slows 100x. Keep retrieval on CPU.
        overrides = overrides + ["retrieval.device=cpu"]
        cfg["retrieval"]["device"] = "cpu"
    llm = build_llm(cfg["llm"])
    with Tracker(cfg, "agent") as tr:
        t0 = time.time()
        df = asyncio.run(evaluate_agent(cfg, tools, queries_for(cfg, args), tool_counts(cfg, args), llm, tracker=tr, overrides=overrides))
        s = summarize_agent(df)
        for _, r in s.iterrows():
            tr.log_metrics({k: v for k, v in r.items() if k != "tool_count"}, step=int(r["tool_count"]))
        print(f"\n== {name} (agent, {cfg['llm']['provider']}:{cfg['llm']['model']}, {time.time() - t0:.0f}s)")
        print(s[["tool_count", "tool_accuracy", "args_valid", "task_success", "prompt_tokens_per_query", "latency_ms_total_p50", "fail_retriever", "fail_llm"]].to_string(index=False))


STAGES = {"retrieval": run_retrieval, "tokens": run_tokens, "rerank_sweep": run_rerank_sweep, "latency": run_latency, "agent": run_agent}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", action="append", default=[], help="config name(s); repeatable")
    ap.add_argument("--suite", choices=["retrieval", "ablation", "agent", "full"])
    ap.add_argument("--stage", choices=list(STAGES) + ["report"], default="retrieval")
    ap.add_argument("--split", choices=["dev", "test", "all"])
    ap.add_argument("--tool-counts", type=int, nargs="+")
    ap.add_argument("--limit", type=int, help="only the first N queries (smoke tests)")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="config override, repeatable")
    ap.add_argument("--llm-config", help="take the llm/tokens sections from this config (e.g. llm_ollama)")
    ap.add_argument("--tracking", choices=["mlflow", "wandb", "none"])
    ap.add_argument("--skip-agent", action="store_true")
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()

    if args.stage == "report" and not args.suite:
        from eval.report import build_report

        build_report()
        return

    tools = load_tools()
    plan: list[tuple[str, str]] = [(args.stage, c) for c in args.config]
    if args.suite:
        suites = ["retrieval", "ablation", "agent"] if args.suite == "full" else [args.suite]
        if args.suite == "full":
            plan += [("tokens", "hybrid_rerank_expansion"), ("latency", "hybrid_rerank"), ("rerank_sweep", "hybrid_rrf_expansion")]
        seen = set()
        for s in suites:
            spec = yaml.safe_load((CONFIGS / "suites" / f"{s}.yaml").read_text())
            if spec["stage"] == "agent" and args.skip_agent:
                continue
            for c in spec["configs"]:
                if (spec["stage"], c) not in seen:
                    seen.add((spec["stage"], c))
                    plan.append((spec["stage"], c))
    if not plan:
        ap.error("give --config or --suite")
    for stage, name in plan:
        print(f"\n### {stage}: {name}", flush=True)
        STAGES[stage](name, args, tools)
    if args.suite and not args.no_report:
        from eval.report import build_report

        build_report()


if __name__ == "__main__":
    main()
