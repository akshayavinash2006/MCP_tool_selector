"""Registry MCP server.

    python -m registry.server --config hybrid_rerank                  # stdio (default)
    python -m registry.server --config hybrid_rerank --transport http --port 8765

Tools exposed:
    search_tools(query, k=5)   -> [{name, server, short_description, score}]
    load_tool(name)            -> {name, description, input_schema, server}
    <loaded tools>             -> proxied to the owning MCP server (proxy mode, default)

After ``load_tool`` the server sends ``notifications/tools/list_changed``, so any MCP
client that honours it (e.g. Claude Desktop) sees the loaded tool appear and can call it
through the registry. With ``--admin`` hidden ``_admin_*`` tools let the evaluation
harness scope the search to a tool subset, reset state and read retrieval logs.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import os
from collections.abc import AsyncIterator
from typing import Any

import mcp.types as types
from mcp.server.lowlevel import NotificationOptions, Server
from mcp.server.models import InitializationOptions

from core.config import load_config
from core.data import load_tools
from registry.core import META_TOOLS, RegistryCore
from retrieval.pipeline import RetrievalPipeline

log = logging.getLogger("registry")

ADMIN_TOOLS = [
    types.Tool(name="_admin_set_scope", description="[harness] restrict search to these tool_ids (null = all)",
               inputSchema={"type": "object", "properties": {"tool_ids": {"type": ["array", "null"], "items": {"type": "string"}}}}),
    types.Tool(name="_admin_reset", description="[harness] unload tools, clear search log, optionally reset sandbox state",
               inputSchema={"type": "object", "properties": {"reset_state": {"type": "boolean"}}}),
    types.Tool(name="_admin_search_log", description="[harness] retrieval log since the last reset",
               inputSchema={"type": "object", "properties": {}}),
    types.Tool(name="_admin_note_failure", description="[harness] a tool call failed: widen the next search (fallback)",
               inputSchema={"type": "object", "properties": {}}),
]


def _to_mcp_tool(schema: dict[str, Any]) -> types.Tool:
    fn = schema["function"]
    return types.Tool(name=fn["name"], description=fn["description"], inputSchema=fn["parameters"])


def _text(obj: Any) -> list[types.TextContent]:
    return [types.TextContent(type="text", text=obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, default=str))]


def build_core(config: str, overrides: list[str] | None = None) -> tuple[RegistryCore, dict[str, Any]]:
    cfg = load_config(config, overrides)
    tools = load_tools()
    pipeline = RetrievalPipeline(cfg["retrieval"], tools, llm=None)
    agent_cfg = cfg.get("agent", {})
    return RegistryCore(tools, pipeline, default_k=int(agent_cfg.get("k", 5)), max_loaded=int(agent_cfg.get("max_loaded", 12))), cfg


def build_server(config: str, overrides: list[str] | None = None, admin: bool = False, proxy: bool = True,
                 executor_transport: str = "stdio") -> tuple[Server, RegistryCore]:
    from agents.mcp_client import MultiServerClient

    core, _cfg = build_core(config, overrides)
    holder: dict[str, MultiServerClient] = {}

    @contextlib.asynccontextmanager
    async def lifespan(_server: Server) -> AsyncIterator[dict]:
        # Downstream sessions are owned by this long-lived task, then shared by request handlers.
        async with MultiServerClient(executor_transport) as client:
            if proxy:
                await client.connect_all()
            holder["client"] = client
            yield {}

    server: Server = Server("tool-registry", lifespan=lifespan)

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        tools = [_to_mcp_tool(s) for s in META_TOOLS]
        if proxy:
            tools += [_to_mcp_tool(s) for s in core.loaded_schemas()]
        if admin:
            tools += ADMIN_TOOLS
        return tools

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict[str, Any]):
        arguments = arguments or {}
        if name == "search_tools":
            return _text(core.search(arguments.get("query", ""), arguments.get("k")))
        if name == "load_tool":
            try:
                info = core.load(arguments.get("name", ""))
            except ValueError as exc:
                return types.CallToolResult(content=_text(str(exc)), isError=True)
            if proxy:
                with contextlib.suppress(Exception):
                    await server.request_context.session.send_tool_list_changed()
            return _text(info)
        if admin and name.startswith("_admin_"):
            if name == "_admin_set_scope":
                core.set_scope(arguments.get("tool_ids"))
                return _text({"scope_size": len(core.scope) if core.scope else len(core.tools)})
            if name == "_admin_reset":
                core.reset()
                if arguments.get("reset_state"):
                    from servers.state import reset_all

                    reset_all()
                return _text({"ok": True})
            if name == "_admin_search_log":
                return _text(core.last_search_info())
            if name == "_admin_note_failure":
                core.note_call_failed()
                return _text({"ok": True})
        if proxy and name in core.loaded:
            res = await holder["client"].call(core.loaded[name].tool_id, arguments)
            if not res.ok:
                core.note_call_failed()
            return types.CallToolResult(content=_text(res.text), isError=not res.ok)
        return types.CallToolResult(content=_text(f"unknown tool {name!r}: load it with load_tool first"), isError=True)

    return server, core


async def run_stdio(server: Server) -> None:
    from mcp.server.stdio import stdio_server

    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options(NotificationOptions(tools_changed=True)))


def run_http(server: Server, host: str, port: int) -> None:
    import uvicorn
    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
    from starlette.applications import Starlette
    from starlette.routing import Mount

    manager = StreamableHTTPSessionManager(app=server, stateless=False)

    async def handle(scope, receive, send):
        await manager.handle_request(scope, receive, send)

    @contextlib.asynccontextmanager
    async def app_lifespan(_app) -> AsyncIterator[None]:
        async with manager.run():
            yield

    app = Starlette(routes=[Mount("/mcp", app=handle)], lifespan=app_lifespan)
    uvicorn.run(app, host=host, port=port, log_level="warning")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=os.environ.get("TOOLRET_CONFIG", "hybrid_rerank"))
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="config override, repeatable")
    ap.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--admin", action="store_true", help="expose hidden _admin_* tools for the evaluation harness")
    ap.add_argument("--no-proxy", action="store_true", help="only expose the meta-tools; the client executes tools itself")
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    server, core = build_server(args.config, args.set, admin=args.admin, proxy=not args.no_proxy)
    # Load every retrieval model now, before the transport starts. On Windows, the stdio
    # transport keeps a thread blocked in a synchronous read of stdin, and importing scipy
    # (pulled in lazily by sentence-transformers) stalls until stdin receives data. The
    # client is waiting for our reply, so a lazy load on the first search deadlocks forever.
    core.full_pipeline.search("warm up", k=1)
    if args.transport == "http":
        run_http(server, args.host, args.port)
    else:
        import anyio

        anyio.run(run_stdio, server)


if __name__ == "__main__":
    main()
