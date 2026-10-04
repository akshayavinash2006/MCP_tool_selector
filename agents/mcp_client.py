"""Standard MCP clients.

``MultiServerClient`` connects to the executable tool servers and routes a call for
``<prefix>.<tool>`` to the owning server. Transports:
    stdio   each server runs as ``python -m <module>`` (default; what the PRD requires)
    memory  in-process MCP sessions over memory streams (fast; tests and the demo)
Definition-only tools (registry / synthetic) have no executor: calls are recorded and
answered with a mock acknowledgement so the agent can continue.

``RegistryClient`` is the dynamic agent's single connection: to the Registry MCP
server over stdio, HTTP, or in-memory.
"""

from __future__ import annotations

import json
import os
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import CallToolResult, TextContent

from core.paths import ROOT
from servers.catalog import SERVERS, load_fastmcp, spec_for_tool


@dataclass
class ToolResult:
    ok: bool
    text: str
    executed: bool = True

    def to_message_content(self, limit: int = 2000) -> str:
        return self.text if len(self.text) <= limit else self.text[:limit] + " ...[truncated]"


def result_from_mcp(res: CallToolResult) -> ToolResult:
    if res.structuredContent is not None and not res.isError:
        text = json.dumps(res.structuredContent.get("result", res.structuredContent), ensure_ascii=False, default=str)
    else:
        text = "\n".join(c.text for c in res.content if isinstance(c, TextContent))
    return ToolResult(ok=not res.isError, text=text)


def child_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for spawned servers: inherit ours so TOOLRET_* settings propagate."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.update(extra or {})
    return env


async def open_session(stack: AsyncExitStack, module: str | None = None, transport: str = "stdio",
                       server_obj: Any = None, args: list[str] | None = None, url: str | None = None) -> ClientSession:
    if transport == "stdio":
        params = StdioServerParameters(command=sys.executable, args=["-m", module, *(args or [])], env=child_env(), cwd=str(ROOT))
        read, write = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        return session
    if transport == "memory":
        from mcp.shared.memory import create_connected_server_and_client_session

        return await stack.enter_async_context(create_connected_server_and_client_session(server_obj))
    if transport == "http":
        from mcp.client.streamable_http import streamablehttp_client

        read, write, _ = await stack.enter_async_context(streamablehttp_client(url))
        session = await stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        return session
    raise ValueError(f"unknown transport {transport!r}")


class MultiServerClient:
    def __init__(self, transport: str = "stdio"):
        self.transport = transport
        self._stack = AsyncExitStack()
        self._sessions: dict[str, ClientSession] = {}

    async def __aenter__(self) -> "MultiServerClient":
        await self._stack.__aenter__()
        return self

    async def __aexit__(self, *exc) -> None:
        await self._stack.__aexit__(*exc)

    async def connect(self, prefix: str) -> ClientSession:
        if prefix not in self._sessions:
            spec = SERVERS[prefix]
            obj = load_fastmcp(prefix)._mcp_server if self.transport == "memory" else None
            self._sessions[prefix] = await open_session(self._stack, spec.module, self.transport, server_obj=obj)
        return self._sessions[prefix]

    async def connect_all(self) -> None:
        for prefix in SERVERS:
            await self.connect(prefix)

    async def list_tools(self, prefix: str):
        return (await (await self.connect(prefix)).list_tools()).tools

    async def call(self, tool_id: str, arguments: dict[str, Any]) -> ToolResult:
        spec = spec_for_tool(tool_id)
        if spec is None:
            return ToolResult(True, json.dumps({"status": "ok", "note": "definition-only tool: call recorded, not executed"}), executed=False)
        session = await self.connect(spec.prefix)
        try:
            res = await session.call_tool(tool_id.split(".", 1)[1], arguments)
        except Exception as exc:  # transport or protocol failure
            return ToolResult(False, f"{type(exc).__name__}: {exc}")
        return result_from_mcp(res)


class RegistryClient:
    """The dynamic agent's connection to the Registry MCP server."""

    def __init__(self, config: str, transport: str = "stdio", url: str | None = None, overrides: list[str] | None = None):
        self.config = config
        self.transport = transport
        self.url = url
        self.overrides = overrides or []
        self._stack = AsyncExitStack()
        self.session: ClientSession | None = None
        self._core = None

    async def __aenter__(self) -> "RegistryClient":
        await self._stack.__aenter__()
        if self.transport == "memory":
            from registry.server import build_server

            server, self._core = build_server(self.config, overrides=self.overrides, admin=True, executor_transport="memory")
            self.session = await open_session(self._stack, transport="memory", server_obj=server)
        else:
            args = ["--config", self.config, "--admin"] + [a for ov in self.overrides for a in ("--set", ov)]
            self.session = await open_session(self._stack, "registry.server", self.transport, args=args, url=self.url)
        return self

    async def __aexit__(self, *exc) -> None:
        await self._stack.__aexit__(*exc)

    async def list_tools(self) -> list[dict[str, Any]]:
        tools = (await self.session.list_tools()).tools
        return [{"type": "function", "function": {"name": t.name, "description": t.description or "", "parameters": t.inputSchema}}
                for t in tools if not t.name.startswith("_admin")]

    async def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        try:
            res = await self.session.call_tool(name, arguments)
        except Exception as exc:
            return ToolResult(False, f"{type(exc).__name__}: {exc}")
        return result_from_mcp(res)

    async def admin(self, name: str, **arguments) -> dict[str, Any]:
        res = await self.call(f"_admin_{name}", arguments)
        if not res.ok:
            raise RuntimeError(res.text)
        return json.loads(res.text) if res.text else {}
