"""Tool-description expansion: 3-5 synthetic user requests per tool, indexed with it.

The LLM mode is the intended one; the template mode is a deterministic, offline
fallback so the rest of the system works without any LLM.
"""

from __future__ import annotations

import re

from core.data import Tool
from retrieval.text import split_identifier

EXPANSION_PROMPT = """You help index software tools for search. Here is a tool:
name: {name}
description: {description}
parameters: {params}

Write {n} different short requests (5-15 words each) that a university student might type to an AI assistant
when they need exactly this tool. Use everyday wording and vary the phrasing. Do NOT mention the tool name,
do not copy the description, and include concrete example values where natural.
Return one request per line with no numbering."""



def _imperative(description: str) -> str:
    first, _, rest = description.strip().rstrip(".").partition(" ")
    low = first.lower()
    if low.endswith("ies"):
        verb = low[:-3] + "y"
    elif low.endswith(("ches", "shes", "sses", "xes")):
        verb = low[:-2]
    elif low.endswith("s") and not low.endswith("ss"):
        verb = low[:-1]
    else:
        verb = low
    return f"{verb} {rest}".strip()


def template_expand(tool: Tool, n: int = 4) -> list[str]:
    words = split_identifier(tool.name)
    imp = _imperative(tool.description)
    params = ", ".join(split_identifier(p) for p in tool.param_names[:3])
    cands = [
        f"can you {imp}",
        f"I need to {words}",
        f"please {imp}" + (f" (I'll give you the {params})" if params else ""),
        f"help me {words} quickly",
        f"is there a way to {imp}",
    ]
    seen, out = set(), []
    for c in cands:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out[:n]


def expansion_prompt(tool: Tool, n: int = 4) -> str:
    return EXPANSION_PROMPT.format(name=tool.name, description=tool.description, params=", ".join(tool.param_names) or "none", n=n)


def parse_expansion(text: str, tool: Tool, n: int = 4) -> list[str]:
    lines = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", ln).strip().strip('"') for ln in text.splitlines()]
    name_phrase = tool.name.lower()
    preamble = re.compile(r"^(sure|here|certainly|of course|okay|ok)\b", re.I)
    out = [ln for ln in lines if 3 <= len(ln.split()) <= 30 and name_phrase not in ln.lower()
           and not ln.rstrip().endswith(":") and not preamble.match(ln)]
    return out[: max(3, min(5, n))] or template_expand(tool, n)


def llm_expand(llm, tool: Tool, n: int = 4) -> list[str]:
    return parse_expansion(llm.complete(expansion_prompt(tool, n), max_tokens=300), tool, n)


def llm_expand_batch(llm, tools: list[Tool], n: int = 4) -> list[list[str]]:
    texts = llm.complete_batch([expansion_prompt(t, n) for t in tools], max_tokens=300)
    return [parse_expansion(text, t, n) for text, t in zip(texts, tools)]
