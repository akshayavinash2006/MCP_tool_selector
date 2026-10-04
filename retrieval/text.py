"""Text preparation shared by all retrievers."""

from __future__ import annotations

import re

from core.data import Tool

STOPWORDS = frozenset(
    """a an the and or but if then of to in on at by for with from into onto about as is are was were be been being
    it its this that these those i me my we our you your he she they them their what which who whom how when where why
    do does did can could should would will shall may might must please want need like just some any all also so up
    out over under again very too than there here have has had get got not no yes hey hi thanks""".split()
)

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_TOKEN = re.compile(r"[a-z0-9]+")


def split_identifier(name: str) -> str:
    """'get_weatherForecast' -> 'get weather forecast'."""
    return _CAMEL.sub(" ", name).replace("_", " ").replace("-", " ").lower()


def tokenize(text: str, stopwords: bool = True) -> list[str]:
    tokens = _TOKEN.findall(split_identifier(text))
    if stopwords:
        tokens = [t for t in tokens if t not in STOPWORDS]
    return tokens


def tool_text(tool: Tool) -> str:
    """Indexed text: name + description + parameter names (identifiers split into words)."""
    params = " ".join(split_identifier(p) for p in tool.param_names)
    return f"{split_identifier(tool.name)}. {tool.description} Parameters: {params}".strip()


def tool_passages(tool: Tool, expansion: bool) -> list[str]:
    """Passages for multi-vector dense indexing: the tool text, plus one per synthetic query."""
    passages = [tool_text(tool)]
    if expansion:
        passages += [q for q in tool.synthetic_queries if q.strip()]
    return passages


def tool_text_expanded(tool: Tool, expansion: bool) -> str:
    """Single-document form (used by BM25 and by dense 'concat' expansion mode)."""
    text = tool_text(tool)
    if expansion and tool.synthetic_queries:
        text += " Example requests: " + " | ".join(tool.synthetic_queries)
    return text


def short_description(text: str, max_words: int = 30) -> str:
    words = text.split()
    return text if len(words) <= max_words else " ".join(words[:max_words]) + " ..."
