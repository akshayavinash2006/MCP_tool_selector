"""fetch: port of @modelcontextprotocol/server-fetch.

Offline by default: known URLs return canned pages and anything else returns a mock
placeholder, so evaluation is reproducible. Set TOOLRET_ALLOW_NETWORK=1 for real GETs.
"""

from __future__ import annotations

import os
import re
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP("fetch")

CANNED = {
    "https://rvce.edu.in": "RV College of Engineering, Bengaluru. Autonomous institution affiliated to VTU. Departments: CSE, ISE, ECE, ME ...",
    "https://modelcontextprotocol.io": "Model Context Protocol (MCP) is an open protocol that standardizes how applications provide context to LLMs.",
    "https://en.wikipedia.org/wiki/Okapi_BM25": "Okapi BM25 is a ranking function used by search engines to estimate the relevance of documents to a given search query.",
}


def _strip_html(html: str) -> str:
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


@mcp.tool()
def fetch(
    url: Annotated[str, Field(description="URL to fetch")],
    max_length: Annotated[int, Field(description="Maximum number of characters to return")] = 5000,
    start_index: Annotated[int, Field(description="Start returning output at this character index")] = 0,
    raw: Annotated[bool, Field(description="Return raw HTML instead of simplified text")] = False,
) -> str:
    """Fetches a URL from the internet and extracts its contents as markdown-like text."""
    key = url.rstrip("/")
    if key in CANNED:
        text = CANNED[key]
    elif os.environ.get("TOOLRET_ALLOW_NETWORK") == "1":
        import httpx

        resp = httpx.get(url, follow_redirects=True, timeout=15)
        resp.raise_for_status()
        text = resp.text if raw else _strip_html(resp.text)
    else:
        text = f"[mock fetch] Contents of {url} (network disabled during evaluation)."
    return text[start_index : start_index + max_length]


if __name__ == "__main__":
    mcp.run()
