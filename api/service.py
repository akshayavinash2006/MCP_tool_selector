"""Demo runs (baseline vs retrieval agent on one query) and results loading for the API.

Models are loaded once per process and shared. Each run gets a fresh ``RegistryCore``,
and runs are serialized because the tool servers' sandbox state is process-global.
"""

from __future__ import annotations

import csv
import json
import time
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import anyio

from agents.baseline_agent import BaselineAgent
from agents.dynamic_agent import DynamicAgent
from agents.llm import build_llm
from agents.mcp_client import MultiServerClient
from core.config import load_config
from core.data import load_hard_negatives, load_queries, load_tools
from core.paths import RESULTS
from eval.subsets import global_order, global_subset, subset_for_query
from registry.core import RegistryCore
from registry.inproc import InprocRegistry
from retrieval.pipeline import RetrievalPipeline
from servers.state import reset_all

RETRIEVAL_CONFIGS = ["hybrid_rerank_expansion_tuned", "hybrid_rerank_expansion", "hybrid_rerank", "hybrid_rrf",
                     "dense_bge", "dense_e5", "bm25", "hybrid_rerank_expansion_decompose", "hybrid_rerank_expansion_fallback"]
LLM_CONFIGS = [
    {"name": "llm_groq", "label": "Groq API (qwen3.8-27b)"},
    {"name": "llm_ollama", "label": "Ollama local (qwen2.5:7b)"},
    {"name": "_defaults", "label": "HF local (Qwen2.5-3B, slow)"},
    {"name": "llm_mock", "label": "Mock (no LLM, plumbing only)"},
]
# The demo caps the scope at 20-50 tools to stay within hosted-LLM limits (Groq free tier: ~8K tokens/min,
# at most 128 tools per request). The eval harness (configs/_defaults.yaml) still sweeps 10-500.
TOOL_COUNTS = [20, 30, 40, 50]
DEFAULT_TOOL_COUNT = 30
PRESETS = {
    "Single tool": "What's the weather in Bengaluru tomorrow?",
    "Paraphrase": "Book a slot to meet my professor on Friday at 3pm",
    "Multi-tool": "Find my DBMS notes and add a task to revise them tonight",
    "Near-duplicate trap": "Write an email to the HOD but don't send it yet, it's about extending the synopsis deadline",
    "Ambiguous": "Show me what's due this week",
    "Currency": "Convert 50 USD to INR",
}


# ----------------------------------------------------------------------------- shared resources
@lru_cache(maxsize=1)
def corpus():
    tools = load_tools()
    return tools, {t.tool_id: t for t in tools}, global_order([t.tool_id for t in tools])


@lru_cache(maxsize=1)
def hard_negatives() -> dict[str, list[str]]:
    """tool_id -> the tools it is easily confused with (both directions)."""
    out: dict[str, list[str]] = {}
    for p in load_hard_negatives():
        out.setdefault(p["tool_a"], []).append(p["tool_b"])
        out.setdefault(p["tool_b"], []).append(p["tool_a"])
    return out


def _with_hard_negatives(tool_ids: list[str]) -> list[str]:
    neg = hard_negatives()
    return [n for t in tool_ids for n in neg.get(t, [])]


def demo_scope(query: str, gt: list[str] | None, n: int, pipe: RetrievalPipeline) -> list[str]:
    """The N-tool set both agents may use in a demo run.

    Labeled query: ground truth, then its hard negatives (so near-duplicate traps stay in scope),
    then the seeded permutation. Free-text query: there is no ground truth, so the retriever's
    top hits stand in for it (plus their hard negatives), then the executable tools in seeded
    order, then the rest. Without this, a 20-50 tool scope taken in corpus order would never
    contain later servers such as gmail.* or sqlite.*.
    """
    tools, _, order = corpus()
    if gt:
        return subset_for_query(gt, n, order, distractors=_with_hard_negatives(gt))
    hits = pipe.search(query, k=min(n, 10), allow_fallback=False).ids
    executable = {t.tool_id for t in tools if t.source in ("custom", "open_source")}
    priority = hits + _with_hard_negatives(hits) + [t for t in order if t in executable]
    return global_subset(n, order, priority=priority)


def normalize_tool_count(n: int) -> int:
    """Snap legacy/out-of-range counts (e.g. the old 10/100/200/500) to the nearest allowed value."""
    if n <= 0:
        raise ValueError(f"tool_count must be positive (allowed: {TOOL_COUNTS})")
    return min(TOOL_COUNTS, key=lambda c: (abs(c - n), -c))


@lru_cache(maxsize=4)
def pipeline(config_name: str) -> tuple[RetrievalPipeline, dict[str, Any]]:
    cfg = load_config(config_name)
    fb = cfg["retrieval"].setdefault("fallback", {})
    if fb.get("threshold") == "auto":
        tuned = RESULTS / "tuned_thresholds.json"
        fb["threshold"] = json.loads(tuned.read_text()).get(config_name) if tuned.exists() else None
    pipe = RetrievalPipeline(cfg["retrieval"], corpus()[0])
    pipe.search("warm up", k=1)  # load every model now rather than inside the first run
    return pipe, cfg


@lru_cache(maxsize=4)
def llm(llm_config: str):
    return build_llm(load_config(llm_config)["llm"])


@lru_cache(maxsize=1)
def _queries_by_text() -> dict[str, Any]:
    return {q.text.strip().lower(): q for q in load_queries()}


def ground_truth(text: str) -> list[str] | None:
    q = _queries_by_text().get(text.strip().lower())
    return q.ground_truth if q else None


def options() -> dict[str, Any]:
    return {
        "retrieval_configs": RETRIEVAL_CONFIGS,
        "llm_configs": LLM_CONFIGS,
        "tool_counts": TOOL_COUNTS,
        "k_range": [1, 10],
        "presets": [{"label": k, "query": v, "ground_truth": ground_truth(v)} for k, v in PRESETS.items()],
        "defaults": {"retrieval_config": RETRIEVAL_CONFIGS[0], "llm_config": "llm_groq", "tool_count": DEFAULT_TOOL_COUNT, "k": 5, "run_baseline": True},
    }


# ----------------------------------------------------------------------------- runs
@dataclass
class RunRequest:
    query: str
    retrieval_config: str = RETRIEVAL_CONFIGS[0]
    llm_config: str = "llm_groq"
    tool_count: int = DEFAULT_TOOL_COUNT
    k: int = 5
    run_baseline: bool = True


@dataclass
class Job:
    id: str
    request: RunRequest
    status: str = "queued"          # queued | loading | baseline | dynamic | done | error
    ground_truth: list[str] | None = None
    baseline: dict[str, Any] | None = None
    dynamic: dict[str, Any] | None = None
    search: dict[str, Any] | None = None
    error: str | None = None
    created: float = field(default_factory=time.time)
    finished: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "request": self.request.__dict__, "status": self.status, "ground_truth": self.ground_truth,
                "baseline": self.baseline, "dynamic": self.dynamic, "search": self.search, "error": self.error,
                "elapsed_s": round((self.finished or time.time()) - self.created, 1)}


JOBS: dict[str, Job] = {}
_RUN_LOCK = anyio.Lock()
_MAX_JOBS = 50


def _trace_dict(trace) -> dict[str, Any]:
    d = trace.to_dict()
    for c in d["calls"]:
        c["result"] = c["result"][:3000]
    d.pop("extra", None)  # the dynamic agent's search details are returned separately
    return d


def validate(req: RunRequest) -> None:
    if not req.query.strip():
        raise ValueError("query is empty")
    if req.retrieval_config not in RETRIEVAL_CONFIGS:
        raise ValueError(f"unknown retrieval_config {req.retrieval_config!r}")
    if req.llm_config not in {c["name"] for c in LLM_CONFIGS}:
        raise ValueError(f"unknown llm_config {req.llm_config!r}")
    req.tool_count = normalize_tool_count(req.tool_count)
    if not 1 <= req.k <= 10:
        raise ValueError("k must be between 1 and 10")


def create_job(req: RunRequest) -> Job:
    validate(req)
    if len(JOBS) >= _MAX_JOBS:
        for old in sorted(JOBS.values(), key=lambda j: j.created)[: len(JOBS) - _MAX_JOBS + 1]:
            JOBS.pop(old.id, None)
    job = Job(id=uuid.uuid4().hex[:12], request=req, ground_truth=ground_truth(req.query))
    JOBS[job.id] = job
    return job


async def run_job(job: Job) -> None:
    req = job.request
    try:
        async with _RUN_LOCK:
            job.status = "loading"
            tools, by_id, _ = corpus()
            pipe, cfg = await anyio.to_thread.run_sync(pipeline, req.retrieval_config)
            llm_obj = await anyio.to_thread.run_sync(llm, req.llm_config)
            tokenizer = load_config(req.llm_config).get("tokens", {}).get("tokenizer", "tiktoken:cl100k_base")
            gt = job.ground_truth
            scope = await anyio.to_thread.run_sync(demo_scope, req.query, gt, req.tool_count, pipe)

            async with MultiServerClient("memory") as executor:
                if req.run_baseline:
                    job.status = "baseline"
                    reset_all()
                    trace = await BaselineAgent(llm_obj, by_id, executor, tokenizer=tokenizer).run(req.query, scope)
                    job.baseline = _trace_dict(trace)
                job.status = "dynamic"
                core = RegistryCore(tools, pipe, default_k=req.k)
                agent = DynamicAgent(llm_obj, by_id, InprocRegistry(core, executor), mode=cfg["agent"].get("mode", "meta"),
                                     k=req.k, tokenizer=tokenizer)
                trace = await agent.run(req.query, scope if len(scope) < len(tools) else None, reset_state=True)
                job.dynamic = _trace_dict(trace)
                job.search = {key: trace.extra.get(key, []) for key in ("per_search", "reformulated", "subqueries")}
            job.status = "done"
    except Exception as exc:  # surfaced to the UI instead of a silent 500
        job.status, job.error = "error", f"{type(exc).__name__}: {exc}"
    finally:
        job.finished = time.time()


# ----------------------------------------------------------------------------- results
def _num(v: str) -> Any:
    if v in ("True", "False"):
        return v == "True"
    try:
        return float(v)
    except ValueError:
        return v


def _read_csv(name: str) -> list[dict[str, Any]]:
    path = RESULTS / "tables" / f"{name}.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [{k: _num(v) for k, v in row.items()} for row in csv.DictReader(fh)]


def agent_results() -> list[dict[str, Any]]:
    """Latest non-empty agent run per config, aggregated per tool count."""
    latest: dict[str, Any] = {}
    for d in sorted((RESULTS / "runs").glob("*_agent_*"), reverse=True):
        rows_path = d / "rows.jsonl"
        if not rows_path.exists() or rows_path.stat().st_size == 0:
            continue
        rows = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        name = rows[0].get("config_name") or d.name
        if name in latest:
            continue
        model = None
        cfg_path = d / "config.yaml"
        if cfg_path.exists():
            import yaml

            model = (yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}).get("llm", {}).get("model")
        by_n: dict[int, list[dict[str, Any]]] = {}
        for r in rows:
            by_n.setdefault(int(r["tool_count"]), []).append(r)
        points = []
        for n, rs in sorted(by_n.items()):
            completed = [r for r in rs if r.get("steps")]  # rows where at least one LLM call succeeded

            def mean(key, among=rs):
                vals = [r[key] for r in among if r.get(key) is not None]
                return sum(vals) / len(vals) if vals else None
            points.append({"tool_count": n, "n": len(rs), "tool_accuracy": mean("tool_accuracy"), "args_valid": mean("args_valid"),
                           "prompt_tokens": mean("prompt_tokens", completed), "tool_context_tokens": mean("tool_context_tokens", completed),
                           "latency_ms_llm": mean("latency_ms_llm", completed),
                           "overflow_rate": sum(1 for r in rs if (r.get("error") or "").startswith("context_overflow")) / len(rs),
                           "error_rate": sum(1 for r in rs if r.get("error")) / len(rs)})
        latest[name] = {"config_name": name, "mode": rows[0].get("mode"), "run_id": d.name, "model": model, "points": points}
    return list(latest.values())


def results() -> dict[str, Any]:
    tables = {name: _read_csv(name) for name in ("recall5_by_tool_count", "tokens", "rerank_tradeoff", "targets",
                                                  "latency_nfr", "ablation", "expansion_effect", "retrieval_metrics")}
    report = RESULTS / "REPORT.md"
    figures = sorted(p.name for p in (RESULTS / "figures").glob("*.svg")) if (RESULTS / "figures").exists() else []
    return {"tables": tables, "agent": agent_results(), "report_md": report.read_text(encoding="utf-8") if report.exists() else "",
            "figures": figures}
