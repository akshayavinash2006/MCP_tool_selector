"""End-to-end agent evaluation: baseline (all tools in prompt) vs dynamic retrieval agent.

Each (query, tool count, seed) produces one run-log row with the PRD columns. Failures
are attributed to the retriever (a required tool was never retrieved) or to the LLM
(it was retrieved but not called / called wrongly).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from agents.baseline_agent import BaselineAgent
from agents.common import AgentTrace
from agents.dynamic_agent import DynamicAgent
from agents.mcp_client import MultiServerClient, RegistryClient
from core.data import Query, Tool
from eval.metrics import expected_args_match, retrieval_metrics, tool_accuracy
from eval.subsets import global_order, subset_for_query
from servers.state import reset_all


def score_trace(q: Query, trace: AgentTrace, tools: dict[str, Tool], mode: str, k: int, llm_cfg: dict[str, Any]) -> dict[str, Any]:
    chosen = trace.chosen_tools
    acc = tool_accuracy(chosen, q.ground_truth, q.match_any)
    domain = trace.domain_calls
    args_ok = bool(domain) and all(bool(c.args_valid) for c in domain)

    task_success = None
    if all(tools[g].source == "custom" for g in q.ground_truth):
        def satisfied(g: str) -> bool:
            return any(c.tool_id == g and c.ok and c.args_valid and expected_args_match(q.expected_args.get(g, {}), c.arguments) for c in domain)
        needed = q.ground_truth
        task_success = float(any(satisfied(g) for g in needed) if q.match_any else all(satisfied(g) for g in needed))

    row: dict[str, Any] = {
        "query_id": q.query_id, "type": q.type, "text": q.text, "ground_truth": q.ground_truth,
        "retrieved_tools": trace.retrieved_tools if mode != "baseline" else [],
        "chosen_tools": chosen,
        "tool_accuracy": acc,
        "exact_tool_set": float(set(chosen) == set(q.ground_truth)) if not q.match_any else acc,
        "args_valid": float(args_ok),
        "task_success": task_success,
        "n_domain_calls": len(domain),
        "n_meta_calls": len(trace.calls) - len(domain),
        "steps": trace.steps,
        "prompt_tokens": trace.prompt_tokens,
        "completion_tokens": trace.completion_tokens,
        "max_prompt_tokens": trace.max_prompt_tokens,
        "tool_context_tokens": trace.tool_context_tokens,
        "latency_ms_retrieval": trace.latency_ms_retrieval,
        "latency_ms_llm": trace.latency_ms_llm,
        "latency_ms_total": trace.latency_ms_total,
        "cost_usd": trace.prompt_tokens / 1e6 * float(llm_cfg.get("price_per_mtok_in", 0.0))
                    + trace.completion_tokens / 1e6 * float(llm_cfg.get("price_per_mtok_out", 0.0)),
        "fallback_used": trace.fallback_used,
        "error": trace.error,
        "final_answer": trace.final_answer[:500],
        "calls": [{"name": c.name, "arguments": c.arguments, "ok": c.ok, "args_valid": c.args_valid} for c in trace.calls],
    }
    if mode != "baseline":
        m = retrieval_metrics(trace.retrieved_tools, q.ground_truth, [k], q.match_any)
        row.update(recall_at_k=m[f"recall@{k}"], rr=m["rr"], ndcg_at_k=m[f"ndcg@{k}"])
        retrieved_ok = bool(set(trace.retrieved_tools) & set(q.ground_truth)) if q.match_any else set(q.ground_truth) <= set(trace.retrieved_tools)
    else:
        row.update(recall_at_k=None, rr=None, ndcg_at_k=None)
        retrieved_ok = True
    if acc == 1.0:
        cause = None
    elif trace.error:
        cause = trace.error.split(":", 1)[0]  # context_overflow | llm_error
    else:
        cause = "retriever" if not retrieved_ok else "llm"
    row["failure_cause"] = cause
    return row


async def evaluate_agent(cfg: dict[str, Any], tools: list[Tool], queries: list[Query], tool_counts: list[int], llm,
                         tracker=None, overrides: list[str] | None = None, progress: bool = True) -> pd.DataFrame:
    agent_cfg = cfg.get("agent", {})
    mode = agent_cfg.get("mode", "meta")
    k = int(agent_cfg.get("k", 5))
    tokenizer = cfg.get("tokens", {}).get("tokenizer", "tiktoken:cl100k_base")
    eval_cfg = cfg.get("eval", {})
    order = global_order([t.tool_id for t in tools], eval_cfg.get("subset_seed", 1234))
    by_id = {t.tool_id: t for t in tools}
    seeds = eval_cfg.get("seeds", [0])
    reset = bool(eval_cfg.get("reset_state", True))
    rows: list[dict[str, Any]] = []

    async def loop(run_one):
        total = len(tool_counts) * len(queries) * len(seeds)
        done = 0
        for seed in seeds:
            getattr(llm, "inner", llm).seed = seed  # CachedLLM wraps the backend; the seed belongs to it
            for n in tool_counts:
                for q in queries:
                    ids = subset_for_query(q.ground_truth, n, order)
                    trace = await run_one(q, ids, n)
                    row = {"config_name": cfg["name"], "mode": mode, "tool_count": n, "seed": seed,
                           **score_trace(q, trace, by_id, mode, k, cfg.get("llm", {}))}
                    rows.append(row)
                    if tracker:
                        tracker.log_row(row)
                    done += 1
                    if progress and (done % 10 == 0 or done == total):
                        acc = sum(r["tool_accuracy"] for r in rows) / len(rows)
                        print(f"  [{cfg['name']}] {done}/{total}  running tool accuracy {acc:.3f}", flush=True)

    if mode == "baseline":
        async with MultiServerClient(agent_cfg.get("executor_transport", "stdio")) as executor:
            agent = BaselineAgent(llm, by_id, executor, int(agent_cfg.get("max_steps", 10)), tokenizer)

            async def run_one(q, ids, n):
                if reset:
                    reset_all()
                return await agent.run(q.text, ids)

            await loop(run_one)
    else:
        transport = agent_cfg.get("registry_transport", "stdio")
        async with RegistryClient(cfg["_config_ref"], transport=transport, overrides=overrides) as registry:
            agent = DynamicAgent(llm, by_id, registry, mode=mode, k=k, max_steps=int(agent_cfg.get("max_steps", 10)), tokenizer=tokenizer)

            async def run_one(q, ids, n):
                return await agent.run(q.text, None if n >= len(tools) else ids, reset_state=reset)

            await loop(run_one)
    return pd.DataFrame(rows)


def summarize_agent(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("tool_count")
    out = pd.DataFrame({
        "tool_accuracy": g["tool_accuracy"].mean(),
        "exact_tool_set": g["exact_tool_set"].mean(),
        "args_valid": g["args_valid"].mean(),
        "task_success": g["task_success"].mean(),
        "prompt_tokens_per_query": g["prompt_tokens"].mean(),
        "max_prompt_tokens": g["max_prompt_tokens"].mean(),
        "tool_context_tokens": g["tool_context_tokens"].mean(),
        "latency_ms_retrieval": g["latency_ms_retrieval"].mean(),
        "latency_ms_total_p50": g["latency_ms_total"].median(),
        "fallback_rate": g["fallback_used"].mean(),
        "context_overflow_rate": g["error"].apply(lambda s: s.fillna("").str.startswith("context_overflow").mean()),
        "fail_retriever": g["failure_cause"].apply(lambda s: (s == "retriever").mean()),
        "fail_llm": g["failure_cause"].apply(lambda s: (s == "llm").mean()),
        "n": g["query_id"].count(),
    })
    return out.reset_index()
