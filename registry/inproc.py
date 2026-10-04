"""In-process registry with the same interface as ``agents.mcp_client.RegistryClient``.

Used by the Streamlit demo so the retrieval models are loaded once per process instead
of once per request. Tool execution still goes over MCP (in-memory sessions).
"""

from __future__ import annotations

import json
from typing import Any

from agents.mcp_client import MultiServerClient, ToolResult
from registry.core import META_TOOLS, RegistryCore


class InprocRegistry:
    def __init__(self, core: RegistryCore, executor: MultiServerClient):
        self.core = core
        self.executor = executor

    async def list_tools(self) -> list[dict[str, Any]]:
        return list(META_TOOLS) + self.core.loaded_schemas()

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        try:
            if name == "search_tools":
                return ToolResult(True, json.dumps(self.core.search(arguments.get("query", ""), arguments.get("k"))))
            if name == "load_tool":
                return ToolResult(True, json.dumps(self.core.load(arguments.get("name", ""))))
        except ValueError as exc:
            return ToolResult(False, str(exc))
        if name in self.core.loaded:
            res = await self.executor.call(self.core.loaded[name].tool_id, arguments)
            if not res.ok:
                self.core.note_call_failed()
            return res
        return ToolResult(False, f"unknown tool {name!r}: load it with load_tool first")

    async def admin(self, name: str, **kw) -> dict[str, Any]:
        if name == "set_scope":
            self.core.set_scope(kw.get("tool_ids"))
            return {}
        if name == "reset":
            self.core.reset()
            if kw.get("reset_state"):
                from servers.state import reset_all

                reset_all()
            return {}
        if name == "search_log":
            return self.core.last_search_info()
        if name == "note_failure":
            self.core.note_call_failed()
            return {}
        raise ValueError(name)
