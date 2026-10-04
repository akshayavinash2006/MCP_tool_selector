"""Pieces shared by the baseline and dynamic agents."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from typing import Any

import anyio

from agents.llm import ContextOverflow, LLMResponse
from core.tokens import count_tokens, count_tools_tokens
from eval.metrics import args_valid
from servers.state import today

BASELINE_SYSTEM = """You are an assistant for a university student (RVCE, CSE, section A). Today is {today} ({weekday}).
Use the provided tools to carry out the user's request: call every tool the request needs, with arguments that
follow each tool's schema, then give a brief final answer. Do not ask follow-up questions; make reasonable assumptions."""

DYNAMIC_SYSTEM = """You are an assistant for a university student (RVCE, CSE, section A). Today is {today} ({weekday}).
You cannot see the tools directly. To act on a request:
1. Call search_tools with a short plain-language description of the capability you need.
2. Call load_tool with the name of the best matching result (read the descriptions carefully: similar tools differ in details).
3. Call the loaded tool with arguments that follow its schema.
If the request needs several actions, repeat these steps for each action. If no result fits, search again with different words.
Do not ask follow-up questions; make reasonable assumptions. Finish with a brief final answer."""


def system_prompt(template: str) -> str:
    d = today()
    return template.format(today=d.isoformat(), weekday=d.strftime("%A"))


@dataclass
class CallRecord:
    name: str
    tool_id: str | None
    arguments: dict[str, Any]
    ok: bool
    result: str
    args_valid: bool | None = None
    meta: bool = False


@dataclass
class AgentTrace:
    query: str
    calls: list[CallRecord] = field(default_factory=list)
    final_answer: str = ""
    steps: int = 0
    prompt_tokens: int = 0            # summed over all LLM calls (what you pay for)
    completion_tokens: int = 0
    max_prompt_tokens: int = 0        # the largest single prompt
    tool_context_tokens: int = 0      # max tokens spent on tool schemas + registry results in one prompt
    latency_ms_llm: float = 0.0
    latency_ms_tools: float = 0.0
    latency_ms_retrieval: float = 0.0
    latency_ms_total: float = 0.0
    retrieved_tools: list[str] = field(default_factory=list)
    fallback_used: bool = False
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def domain_calls(self) -> list[CallRecord]:
        return [c for c in self.calls if not c.meta]

    @property
    def chosen_tools(self) -> list[str]:
        return list(dict.fromkeys(c.tool_id for c in self.domain_calls if c.tool_id))

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["chosen_tools"] = self.chosen_tools
        return d


async def llm_step(llm, messages, tools, trace: AgentTrace, tokenizer: str) -> LLMResponse | None:
    """One LLM call with bookkeeping. Returns None (and records the error) on overflow or
    provider failure, so one bad request ends this query instead of the whole eval run."""
    try:
        resp: LLMResponse = await anyio.to_thread.run_sync(lambda: llm.chat(messages, tools))
    except ContextOverflow as exc:
        trace.error = f"context_overflow: {exc}"
        return None
    except Exception as exc:  # network / auth / provider errors
        trace.error = f"llm_error: {type(exc).__name__}: {str(exc)[:300]}"
        return None
    trace.steps += 1
    trace.prompt_tokens += resp.prompt_tokens
    trace.completion_tokens += resp.completion_tokens
    trace.max_prompt_tokens = max(trace.max_prompt_tokens, resp.prompt_tokens)
    trace.latency_ms_llm += resp.latency_ms
    registry_text = "".join(m["content"] for m in messages if m["role"] == "tool" and m.get("name") in ("search_tools", "load_tool"))
    ctx = count_tools_tokens(tools or [], tokenizer) + (count_tokens(registry_text, tokenizer) if registry_text else 0)
    trace.tool_context_tokens = max(trace.tool_context_tokens, ctx)
    return resp


def validate_call(schema: dict[str, Any] | None, arguments: dict[str, Any]) -> bool:
    return schema is not None and args_valid(arguments, schema)


def tool_message(call_id: str, name: str, content: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": call_id, "name": name, "content": content}


class Timer:
    def __enter__(self):
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.ms = (time.perf_counter() - self.t0) * 1000


def compact_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)
