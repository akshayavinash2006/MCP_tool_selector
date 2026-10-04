"""Query decomposition for multi-tool tasks (max 3 subtasks).

``heuristic`` splits on sequencing conjunctions and keeps pieces that carry enough
content; ``llm`` asks the model for a JSON list of subtasks.
"""

from __future__ import annotations

import json
import re

from retrieval.text import tokenize

_SPLIT = re.compile(
    r"\s*(?:;|,?\s+and\s+then\s+|,?\s+then\s+|,?\s+after\s+that\s+|,?\s+and\s+also\s+|,?\s+also\s+|\.\s+|,\s+and\s+|\s+and\s+(?=(?:add|create|send|set|remind|put|book|schedule|email|mail|check|find|show|tell|save|draft|convert|get|make|look|list|read|open|write|move|delete|mark|search|note|share|post|message|text|notify|block|ask|log)\b))\s*",
    re.I,
)

DECOMPOSE_PROMPT = """Split the user request into the separate actions an assistant must perform, each needing a different tool.
Return a JSON list of at most {max_subtasks} short strings. If it is a single action, return a list with one string.
Request: {query}
JSON:"""


def heuristic_decompose(query: str, max_subtasks: int = 3) -> list[str]:
    parts = [p.strip(" ,.") for p in _SPLIT.split(query) if p and p.strip(" ,.")]
    merged: list[str] = []
    for p in parts:
        if merged and len(tokenize(p)) < 2:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    if len(merged) > max_subtasks:
        merged = merged[: max_subtasks - 1] + [" ".join(merged[max_subtasks - 1 :])]
    return merged or [query]


def llm_decompose(llm, query: str, max_subtasks: int = 3) -> list[str]:
    text = llm.complete(DECOMPOSE_PROMPT.format(query=query, max_subtasks=max_subtasks), max_tokens=200)
    m = re.search(r"\[.*\]", text, re.S)
    if m:
        try:
            items = [str(s).strip() for s in json.loads(m.group(0)) if str(s).strip()]
            if items:
                return items[:max_subtasks]
        except json.JSONDecodeError:
            pass
    return heuristic_decompose(query, max_subtasks)


def decompose(query: str, method: str = "heuristic", max_subtasks: int = 3, llm=None) -> list[str]:
    if method == "llm" and llm is not None:
        return llm_decompose(llm, query, max_subtasks)
    return heuristic_decompose(query, max_subtasks)
