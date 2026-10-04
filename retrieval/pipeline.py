"""The configurable retrieval pipeline.

    query -> [decompose] -> BM25 / dense rankers -> RRF -> [cross-encoder rerank] -> top-k
                                                        -> [fallback: reformulate, retry with 2k]

Everything is driven by the ``retrieval`` section of a config (see configs/_defaults.yaml),
so swapping models, fusion or reranking needs no code changes.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from core.data import Tool
from retrieval.bm25 import BM25Retriever
from retrieval.decompose import decompose
from retrieval.dense import DenseRetriever
from retrieval.fusion import rrf
from retrieval.rerank import CrossEncoderReranker
from retrieval.text import tokenize

REFORMULATE_PROMPT = """Rewrite the user's request as one short, explicit sentence describing the software
capability (tool) needed to fulfil it. Use plain verbs and nouns, no pleasantries.
Request: {query}
Rewritten:"""


@dataclass
class ScoredTool:
    tool_id: str
    score: float
    components: dict[str, float] = field(default_factory=dict)


@dataclass
class SearchResult:
    query: str
    results: list[ScoredTool]
    timings_ms: dict[str, float]
    confidence: float
    fallback_used: bool = False
    reformulated: str | None = None
    subqueries: list[str] = field(default_factory=list)

    @property
    def ids(self) -> list[str]:
        return [r.tool_id for r in self.results]


class RetrievalPipeline:
    def __init__(self, cfg: dict[str, Any], tools: list[Tool], llm=None, reranker: CrossEncoderReranker | None = None):
        self.cfg = cfg
        self.llm = llm
        self.tools = tools
        self.by_id = {t.tool_id: t for t in tools}
        rankers = cfg.get("rankers", ["bm25", "dense"])
        exp_cfg = cfg.get("expansion", {}) or {}
        expansion = bool(exp_cfg.get("enabled", False))
        device = cfg.get("device", "auto")
        self.retrievers: list[Any] = []
        if "bm25" in rankers:
            b = cfg.get("bm25", {}) or {}
            self.retrievers.append(
                BM25Retriever(k1=b.get("k1", 1.5), b=b.get("b", 0.75), stopwords=b.get("stopwords", True), expansion=expansion).fit(tools)
            )
        if "dense" in rankers:
            d = cfg.get("dense", {}) or {}
            models = d.get("models") or [d.get("model", "bge")]
            for m in models:
                self.retrievers.append(
                    DenseRetriever(m, device=device, expansion=expansion, expansion_mode=exp_cfg.get("dense_mode", "multi_vector")).fit(tools)
                )
        if not self.retrievers:
            raise ValueError("retrieval.rankers must include bm25 and/or dense")
        r = cfg.get("rerank", {}) or {}
        self.rerank_enabled = bool(r.get("enabled", False))
        self.rerank_top_n = int(r.get("top_n", 30))
        if self.rerank_enabled:
            self.reranker = reranker or CrossEncoderReranker(r.get("model", "BAAI/bge-reranker-base"), device=device)
        else:
            self.reranker = reranker
        f = cfg.get("fusion", {}) or {}
        self.rrf_k = int(f.get("k", 60))
        self.candidates = int(f.get("candidates", 50))
        self.decompose_cfg = cfg.get("decompose", {}) or {}
        self.fallback_cfg = cfg.get("fallback", {}) or {}

    # ------------------------------------------------------------------ helpers
    def restrict(self, tool_ids: list[str] | set[str]) -> "RetrievalPipeline":
        """A pipeline over a subset of the tools (scaling experiments). Embeddings and
        reranker scores are shared through caches, so this is cheap."""
        keep = set(tool_ids)
        subset = [t for t in self.tools if t.tool_id in keep]
        return RetrievalPipeline(self.cfg, subset, llm=self.llm, reranker=self.reranker)

    @property
    def fallback_threshold(self) -> float | None:
        if not self.fallback_cfg.get("enabled", False):
            return None
        th = self.fallback_cfg.get("threshold")
        return float(th) if isinstance(th, (int, float)) else None

    def reformulate(self, query: str) -> str:
        if self.llm is not None and self.fallback_cfg.get("reformulate", "llm") == "llm":
            try:
                text = self.llm.complete(REFORMULATE_PROMPT.format(query=query), max_tokens=60).strip()
                if text:
                    return text.splitlines()[0].strip().strip('"')
            except Exception:
                pass
        return " ".join(tokenize(query)) or query

    # ------------------------------------------------------------------ search
    def _search_once(self, query: str, depth: int) -> SearchResult:
        timings: dict[str, float] = {}
        rankings: list[list[str]] = []
        components: dict[str, dict[str, float]] = {}
        for ret in self.retrievers:
            t0 = time.perf_counter()
            hits = ret.search(query, self.candidates)
            timings[f"{ret.name}_ms"] = (time.perf_counter() - t0) * 1000
            rankings.append([tid for tid, _ in hits])
            for rank, (tid, s) in enumerate(hits, start=1):
                comp = components.setdefault(tid, {})
                comp[f"{ret.name}_score"] = s
                comp[f"{ret.name}_rank"] = rank

        t0 = time.perf_counter()
        if len(rankings) == 1:
            fused = [(tid, components[tid][f"{self.retrievers[0].name}_score"]) for tid in rankings[0]]
        else:
            fused = rrf(rankings, k=self.rrf_k)
            for tid, s in fused:
                components[tid]["rrf_score"] = s
        timings["fusion_ms"] = (time.perf_counter() - t0) * 1000

        results = [ScoredTool(tid, s, components[tid]) for tid, s in fused]
        confidence = self._confidence(results)
        if self.rerank_enabled and results:
            t0 = time.perf_counter()
            head, tail = results[: self.rerank_top_n], results[self.rerank_top_n :]
            scores = self.reranker.score(query, [self.by_id[r.tool_id] for r in head])
            for r, s in zip(head, scores):
                r.components["rerank_score"] = s
                r.score = s
            head.sort(key=lambda r: -r.score)
            # tail keeps its fused order, strictly below every reranked item
            for r in tail:
                r.score = -1.0 + r.score * 1e-6
            results = head + tail
            timings["rerank_ms"] = (time.perf_counter() - t0) * 1000
            confidence = results[0].score
        timings["retrieval_ms"] = sum(v for k, v in timings.items() if k != "retrieval_ms")
        return SearchResult(query, results[:depth], timings, confidence)

    def _confidence(self, results: list[ScoredTool]) -> float:
        if not results:
            return 0.0
        comp = results[0].components
        dense = [v for k, v in comp.items() if k.startswith("dense_") and k.endswith("_score")]
        if dense:
            return max(dense)
        return comp.get("bm25_score", results[0].score)

    def search(self, query: str, k: int = 5, allow_fallback: bool = True) -> SearchResult:
        depth = max(k, 10)
        subqueries: list[str] = []
        if self.decompose_cfg.get("enabled", False):
            subqueries = decompose(query, self.decompose_cfg.get("method", "heuristic"), int(self.decompose_cfg.get("max_subtasks", 3)), self.llm)
        if len(subqueries) > 1:
            parts = [self._search_once(query, self.candidates)] + [self._search_once(s, self.candidates) for s in subqueries]
            res = self._merge(query, parts, depth)
        else:
            subqueries = []
            res = self._search_once(query, depth)
        res.subqueries = subqueries

        th = self.fallback_threshold
        if allow_fallback and th is not None and res.confidence < th:
            t0 = time.perf_counter()
            q2 = self.reformulate(query)
            retry = self._search_once(q2, 2 * depth)
            merged = self._merge(query, [res, retry], 2 * depth)
            merged.timings_ms["reformulate_ms"] = (time.perf_counter() - t0) * 1000 - retry.timings_ms["retrieval_ms"]
            merged.timings_ms["retrieval_ms"] += merged.timings_ms["reformulate_ms"]
            merged.fallback_used = True
            merged.reformulated = q2
            merged.subqueries = subqueries
            res = merged
        res.results = res.results[: (2 * k if res.fallback_used else k)] if k else res.results
        return res

    def _merge(self, query: str, parts: list[SearchResult], depth: int) -> SearchResult:
        fused = rrf([p.ids for p in parts], k=self.rrf_k)
        comps: dict[str, dict[str, float]] = {}
        for p in reversed(parts):  # the first part (original query) wins on conflicts
            for r in p.results:
                comps[r.tool_id] = dict(r.components)
        timings: dict[str, float] = {}
        for p in parts:
            for key, v in p.timings_ms.items():
                timings[key] = timings.get(key, 0.0) + v
        results = [ScoredTool(tid, s, {**comps.get(tid, {}), "merge_rrf": s}) for tid, s in fused[:depth]]
        return SearchResult(query, results, timings, max(p.confidence for p in parts))

    def rank(self, query: str, depth: int = 10, allow_fallback: bool = True) -> SearchResult:
        """Full ranking to ``depth`` for evaluation (metrics@k for several k from one call)."""
        res = self.search(query, k=depth, allow_fallback=allow_fallback)
        return res
