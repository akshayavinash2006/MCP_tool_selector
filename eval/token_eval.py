"""Prompt-size measurement without running an LLM.

For each query and tool count N it measures, with the configured tokenizer:
  baseline   system prompt + all N tool schemas
  retrieval  system prompt + the 2 meta-tool schemas + the search_tools result the
             registry would return (k hits) + the schemas of the tools the agent loads
             (one per required tool)
This isolates the tool-context cost that the PRD's prompt-size requirements are about;
agent runs report the actual per-call token counts as well.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from agents.common import BASELINE_SYSTEM, DYNAMIC_SYSTEM, system_prompt
from core.data import Query, Tool, tool_id_to_fn
from core.tokens import count_tokens, count_tools_tokens
from eval.subsets import global_order, subset_for_query
from registry.core import META_TOOLS
from retrieval.pipeline import RetrievalPipeline
from retrieval.text import short_description


def evaluate_tokens(cfg: dict[str, Any], tools: list[Tool], queries: list[Query], tool_counts: list[int],
                    pipeline: RetrievalPipeline) -> pd.DataFrame:
    tok = cfg.get("tokens", {}).get("tokenizer", "tiktoken:cl100k_base")
    k = int(cfg.get("agent", {}).get("k", 5))
    by_id = {t.tool_id: t for t in tools}
    order = global_order(list(by_id), cfg.get("eval", {}).get("subset_seed", 1234))
    base_sys = count_tokens(system_prompt(BASELINE_SYSTEM), tok)
    dyn_sys = count_tokens(system_prompt(DYNAMIC_SYSTEM), tok)
    meta = count_tools_tokens(META_TOOLS, tok)
    schema_cache: dict[str, int] = {}

    def schema_tokens(tid: str) -> int:
        if tid not in schema_cache:
            schema_cache[tid] = count_tools_tokens([by_id[tid].openai_schema()], tok)
        return schema_cache[tid]

    rows = []
    for n in tool_counts:
        for q in queries:
            ids = subset_for_query(q.ground_truth, n, order)
            pipe = pipeline if n >= len(tools) else pipeline.restrict(ids)
            res = pipe.search(q.text, k=k, allow_fallback=False)
            payload = {"results": [{"name": tool_id_to_fn(r.tool_id), "server": by_id[r.tool_id].server,
                                    "short_description": short_description(by_id[r.tool_id].description), "score": round(r.score, 4)}
                                   for r in res.results]}
            n_loaded = 1 if q.match_any else len(q.ground_truth)
            loaded = [r.tool_id for r in res.results[:n_loaded]]
            baseline_ctx = count_tools_tokens([by_id[t].openai_schema() for t in ids], tok)
            retrieval_ctx = meta + count_tokens(json.dumps(payload), tok) + sum(schema_tokens(t) for t in loaded)
            rows.append({"tool_count": n, "query_id": q.query_id, "type": q.type,
                         "baseline_tool_tokens": baseline_ctx, "baseline_prompt_tokens": base_sys + baseline_ctx,
                         "retrieval_tool_tokens": retrieval_ctx, "retrieval_prompt_tokens": dyn_sys + retrieval_ctx})
    return pd.DataFrame(rows)


def summarize_tokens(df: pd.DataFrame) -> pd.DataFrame:
    s = df.groupby("tool_count")[["baseline_tool_tokens", "baseline_prompt_tokens", "retrieval_tool_tokens", "retrieval_prompt_tokens"]].mean()
    s["reduction_pct"] = 100 * (1 - s["retrieval_prompt_tokens"] / s["baseline_prompt_tokens"])
    ref = s["retrieval_tool_tokens"].iloc[0]
    s["retrieval_ctx_vs_smallest_pct"] = 100 * (s["retrieval_tool_tokens"] / ref - 1)
    return s.reset_index()
