"""Token counting for prompt-size measurements.

``tokenizer`` in the config is either ``tiktoken:<encoding>`` or a Hugging Face model
id whose tokenizer should be used (ideally the same model that runs the agent, so the
counts are "counted with the LLM's tokenizer").
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any


@lru_cache(maxsize=8)
def _get_counter(spec: str):
    if spec.startswith("tiktoken:"):
        import tiktoken

        enc = tiktoken.get_encoding(spec.split(":", 1)[1])
        return lambda text: len(enc.encode(text, disallowed_special=()))
    try:
        from transformers import AutoTokenizer

        tok = AutoTokenizer.from_pretrained(spec)
        return lambda text: len(tok.encode(text, add_special_tokens=False))
    except Exception:  # offline or unknown model: fall back to a stable approximation
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        return lambda text: len(enc.encode(text, disallowed_special=()))


def count_tokens(text: str, spec: str = "tiktoken:cl100k_base") -> int:
    return _get_counter(spec)(text)


def count_tools_tokens(tool_schemas: list[dict[str, Any]], spec: str = "tiktoken:cl100k_base") -> int:
    """Tokens needed to present these function schemas to the model."""
    if not tool_schemas:
        return 0
    return count_tokens(json.dumps(tool_schemas, ensure_ascii=False), spec)
