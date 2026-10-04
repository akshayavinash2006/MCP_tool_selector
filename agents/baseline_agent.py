"""Baseline agent: all N tool schemas in the prompt, calls executed over MCP."""

from __future__ import annotations

from typing import Any

from agents.common import BASELINE_SYSTEM, AgentTrace, CallRecord, Timer, llm_step, system_prompt, tool_message, validate_call
from agents.mcp_client import MultiServerClient
from core.data import Tool, fn_to_tool_id


class BaselineAgent:
    def __init__(self, llm, tools: dict[str, Tool], executor: MultiServerClient, max_steps: int = 8, tokenizer: str = "tiktoken:cl100k_base"):
        self.llm = llm
        self.tools = tools
        self.executor = executor
        self.max_steps = max_steps
        self.tokenizer = tokenizer

    async def run(self, query: str, tool_ids: list[str]) -> AgentTrace:
        trace = AgentTrace(query=query, retrieved_tools=list(tool_ids))
        schemas = [self.tools[t].openai_schema() for t in tool_ids]
        allowed = set(tool_ids)
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt(BASELINE_SYSTEM)},
            {"role": "user", "content": query},
        ]
        with Timer() as total:
            for _ in range(self.max_steps):
                resp = await llm_step(self.llm, messages, schemas, trace, self.tokenizer)
                if resp is None:
                    break
                messages.append(resp.to_message())
                if not resp.tool_calls:
                    trace.final_answer = resp.content
                    break
                for call in resp.tool_calls:
                    tool_id = fn_to_tool_id(call.name)
                    if tool_id not in allowed:
                        rec = CallRecord(call.name, None, call.arguments, False, f"unknown tool {call.name}", False)
                    else:
                        valid = validate_call(self.tools[tool_id].input_schema, call.arguments)
                        with Timer() as t:
                            res = await self.executor.call(tool_id, call.arguments)
                        trace.latency_ms_tools += t.ms
                        rec = CallRecord(call.name, tool_id, call.arguments, res.ok, res.to_message_content(), valid)
                    trace.calls.append(rec)
                    messages.append(tool_message(call.id, call.name, rec.result))
        trace.latency_ms_total = total.ms
        return trace
