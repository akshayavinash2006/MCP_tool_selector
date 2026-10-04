"""Transport-independent registry logic, shared by the MCP server, the demo and tests."""

from __future__ import annotations

from typing import Any

from core.data import Tool, fn_to_tool_id, tool_id_to_fn
from retrieval.pipeline import RetrievalPipeline, SearchResult
from retrieval.text import short_description

SEARCH_TOOLS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_tools",
        "description": "Search the tool registry for tools that can perform a task. Describe the task in plain words; "
                       "returns the best matching tools with a short description and a relevance score. "
                       "Call load_tool on a result before using it.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What you want to do, in natural language"},
                "k": {"type": "integer", "description": "How many tools to return (default 5)", "default": 5},
            },
            "required": ["query"],
        },
    },
}

LOAD_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "load_tool",
        "description": "Load a tool returned by search_tools so that it becomes callable. Returns its full input schema.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "The tool name exactly as returned by search_tools"}},
            "required": ["name"],
        },
    },
}

META_TOOLS = [SEARCH_TOOLS_SCHEMA, LOAD_TOOL_SCHEMA]


class RegistryCore:
    def __init__(self, tools: list[Tool], pipeline: RetrievalPipeline, default_k: int = 5, max_loaded: int = 12):
        self.tools = {t.tool_id: t for t in tools}
        self.full_pipeline = pipeline
        self.pipeline = pipeline
        self.scope: set[str] | None = None
        self.default_k = default_k
        self.max_loaded = max_loaded
        self.loaded: dict[str, Tool] = {}  # fn_name -> tool
        self.searches: list[SearchResult] = []
        self.widen_next = False  # FR-15: after a failed tool call the next search doubles k

    # ------------------------------------------------------------------ scope
    def set_scope(self, tool_ids: list[str] | None) -> None:
        """Restrict search to a subset (scaling experiments: N in {10..500})."""
        if tool_ids is None or set(tool_ids) >= set(self.tools):
            self.scope, self.pipeline = None, self.full_pipeline
        else:
            self.scope = set(tool_ids)
            self.pipeline = self.full_pipeline.restrict(self.scope)
        self.reset()

    def reset(self) -> None:
        self.loaded.clear()
        self.searches.clear()
        self.widen_next = False

    def visible(self, tool_id: str) -> bool:
        return tool_id in self.tools and (self.scope is None or tool_id in self.scope)

    # ------------------------------------------------------------------ meta-tools
    def search(self, query: str, k: int | None = None) -> dict[str, Any]:
        k = int(k or self.default_k)
        widened = self.widen_next
        if widened:
            k *= 2
            self.widen_next = False
        res = self.pipeline.search(query, k=k)
        self.searches.append(res)
        th = self.pipeline.fallback_threshold
        return {
            "results": [
                {
                    "name": tool_id_to_fn(r.tool_id),
                    "server": self.tools[r.tool_id].server,
                    "short_description": short_description(self.tools[r.tool_id].description),
                    "score": round(float(r.score), 4),
                }
                for r in res.results
            ],
            "low_confidence": bool(th is not None and res.confidence < th and not res.fallback_used),
            "fallback_used": res.fallback_used or widened,
        }

    def resolve(self, name: str) -> Tool:
        name = name.strip()
        for cand in (fn_to_tool_id(name), name):
            if self.visible(cand):
                return self.tools[cand]
        matches = [t for t in self.tools.values() if t.name == name and self.visible(t.tool_id)]
        if len(matches) == 1:
            return matches[0]
        if matches:
            raise ValueError(f"ambiguous tool name {name!r}; use one of {[tool_id_to_fn(m.tool_id) for m in matches]}")
        raise ValueError(f"unknown tool {name!r}; call search_tools first and use a returned name")

    def load(self, name: str) -> dict[str, Any]:
        tool = self.resolve(name)
        if len(self.loaded) >= self.max_loaded and tool.fn_name not in self.loaded:
            self.loaded.pop(next(iter(self.loaded)))  # evict the oldest to keep the prompt bounded
        self.loaded[tool.fn_name] = tool
        return {"name": tool.fn_name, "description": tool.description, "input_schema": tool.input_schema, "server": tool.server}

    def loaded_schemas(self) -> list[dict[str, Any]]:
        return [t.openai_schema() for t in self.loaded.values()]

    def note_call_failed(self) -> None:
        self.widen_next = True

    def last_search_info(self) -> dict[str, Any]:
        merged: list[str] = []
        timings: dict[str, float] = {}
        for s in self.searches:
            merged += [i for i in s.ids if i not in merged]
            for key, v in s.timings_ms.items():
                timings[key] = timings.get(key, 0.0) + v
        return {
            "n_searches": len(self.searches),
            "retrieved": merged,
            "queries": [s.query for s in self.searches],
            "reformulated": [s.reformulated for s in self.searches if s.reformulated],
            "subqueries": [s.subqueries for s in self.searches if s.subqueries],
            "fallback_used": any(s.fallback_used for s in self.searches),
            "timings_ms": timings,
            "per_search": [
                {"query": s.query, "results": [{"tool_id": r.tool_id, "score": r.score, **r.components} for r in s.results], "confidence": s.confidence}
                for s in self.searches
            ],
        }
