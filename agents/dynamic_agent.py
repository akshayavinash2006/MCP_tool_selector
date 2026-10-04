"""Dynamic retrieval agent: starts with only search_tools and load_tool and loads
tools on demand through the Registry MCP server (a standard MCP client connection).

Modes:
    meta      the LLM drives search -> load -> call itself (PRD design)
    prefetch  the harness searches with the raw user request and preloads the top-k
              tools before the first LLM call; the LLM can still search for more
Fallback (FR-15): when a loaded tool errors, the registry widens the next search (k x 2)
and the agent tells the model to search again; low-confidence searches are
reformulated and retried inside the retrieval pipeline.
"""

from __future__ import annotations

import json
from typing import Any

from agents.common import DYNAMIC_SYSTEM, AgentTrace, CallRecord, Timer, llm_step, system_prompt, tool_message, validate_call
from agents.mcp_client import RegistryClient
from core.data import Tool, fn_to_tool_id

META = ("search_tools", "load_tool")


class DynamicAgent:
    def __init__(self, llm, tools: dict[str, Tool], registry: RegistryClient, mode: str = "meta", k: int = 5,
                 max_steps: int = 10, tokenizer: str = "tiktoken:cl100k_base"):
        self.llm = llm
        self.tools = tools
        self.registry = registry
        self.mode = mode
        self.k = k
        self.max_steps = max_steps
        self.tokenizer = tokenizer

    async def run(self, query: str, scope: list[str] | None = None, reset_state: bool = False) -> AgentTrace:
        trace = AgentTrace(query=query)
        await self.registry.admin("set_scope", tool_ids=scope)
        await self.registry.admin("reset", reset_state=reset_state)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt(DYNAMIC_SYSTEM)},
            {"role": "user", "content": query},
        ]
        with Timer() as total:
            if self.mode == "prefetch":
                await self._prefetch(query, messages, trace)
            tools = await self.registry.list_tools()
            for _ in range(self.max_steps):
                resp = await llm_step(self.llm, messages, tools, trace, self.tokenizer)
                if resp is None:
                    break
                messages.append(resp.to_message())
                if not resp.tool_calls:
                    trace.final_answer = resp.content
                    break
                for call in resp.tool_calls:
                    with Timer() as t:
                        res = await self.registry.call(call.name, call.arguments)
                    content = res.to_message_content()
                    if call.name in META:
                        trace.calls.append(CallRecord(call.name, None, call.arguments, res.ok, content, meta=True))
                        if call.name == "load_tool" and res.ok:
                            tools = await self.registry.list_tools()  # honour tools/list_changed
                    else:
                        tool_id = fn_to_tool_id(call.name)
                        known = tool_id in self.tools
                        valid = validate_call(self.tools[tool_id].input_schema, call.arguments) if known else False
                        trace.latency_ms_tools += t.ms
                        trace.calls.append(CallRecord(call.name, tool_id if known else None, call.arguments, res.ok, content, valid))
                        if not res.ok:
                            trace.fallback_used = True
                            content += "\n[The call failed. If this tool is wrong, call search_tools again with different words.]"
                    messages.append(tool_message(call.id, call.name, content))
        trace.latency_ms_total = total.ms
        log = await self.registry.admin("search_log")
        trace.retrieved_tools = log.get("retrieved", [])
        trace.latency_ms_retrieval = float(log.get("timings_ms", {}).get("retrieval_ms", 0.0))
        trace.fallback_used = trace.fallback_used or bool(log.get("fallback_used"))
        trace.extra = {"searches": log.get("queries", []), "reformulated": log.get("reformulated", []),
                       "subqueries": log.get("subqueries", []), "per_search": log.get("per_search", [])}
        return trace

    async def _prefetch(self, query: str, messages: list[dict[str, Any]], trace: AgentTrace) -> None:
        res = await self.registry.call("search_tools", {"query": query, "k": self.k})
        trace.calls.append(CallRecord("search_tools", None, {"query": query, "k": self.k}, res.ok, res.text, meta=True))
        if not res.ok:
            return
        for hit in json.loads(res.text).get("results", []):
            r = await self.registry.call("load_tool", {"name": hit["name"]})
            trace.calls.append(CallRecord("load_tool", None, {"name": hit["name"]}, r.ok, r.text, meta=True))
        messages[0]["content"] += "\nRelevant tools have already been loaded for this request; call them directly, or use search_tools if something else is needed."
