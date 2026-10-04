"""Catalog of executable MCP servers.

``prefix`` is the namespace used in ``tool_id`` (``<prefix>.<tool name>``); ``module``
is run with ``python -m`` to start the server over stdio.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ServerSpec:
    prefix: str
    server_name: str
    module: str
    source: str  # custom | open_source
    tags: tuple[str, ...] = field(default_factory=tuple)
    is_mock: bool = False


SERVERS: dict[str, ServerSpec] = {
    s.prefix: s
    for s in [
        ServerSpec("timetable", "rvce-timetable", "servers.timetable_server", "custom", ("education", "schedule")),
        ServerSpec("notes", "rvce-notes", "servers.notes_server", "custom", ("education", "notes", "files")),
        ServerSpec("tasks", "rvce-tasks", "servers.tasks_server", "custom", ("productivity", "tasks")),
        ServerSpec("utility", "weather-currency", "servers.utility_server", "custom", ("weather", "finance")),
        ServerSpec("filesystem", "filesystem", "servers.opensource.filesystem", "open_source", ("files",)),
        ServerSpec("github", "github", "servers.opensource.github", "open_source", ("developer", "git"), is_mock=True),
        ServerSpec("fetch", "fetch", "servers.opensource.fetch", "open_source", ("web",), is_mock=True),
        ServerSpec("sqlite", "sqlite", "servers.opensource.sqlite", "open_source", ("database",)),
        ServerSpec("gmail", "gmail", "servers.opensource.gmail", "open_source", ("email", "communication"), is_mock=True),
    ]
}


def spec_for_tool(tool_id: str) -> ServerSpec | None:
    return SERVERS.get(tool_id.split(".", 1)[0])


def load_fastmcp(prefix: str):
    """Import a server module in-process and return its FastMCP instance."""
    return importlib.import_module(SERVERS[prefix].module).mcp
