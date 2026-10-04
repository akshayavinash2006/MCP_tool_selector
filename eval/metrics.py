"""Retrieval and agent metrics.

Relevance is binary. For ambiguous queries (``match_any``) the ground truth lists several
acceptable tools and finding any one of them is a full success, so they are scored as
if they had a single relevant item.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import jsonschema


def recall_at_k(retrieved: Sequence[str], relevant: Sequence[str], k: int, match_any: bool = False) -> float:
    if not relevant:
        return 0.0
    top = set(retrieved[:k])
    if match_any:
        return 1.0 if top & set(relevant) else 0.0
    return len(top & set(relevant)) / len(set(relevant))


def reciprocal_rank(retrieved: Sequence[str], relevant: Sequence[str]) -> float:
    rel = set(relevant)
    for i, doc in enumerate(retrieved, start=1):
        if doc in rel:
            return 1.0 / i
    return 0.0


def ndcg_at_k(retrieved: Sequence[str], relevant: Sequence[str], k: int, match_any: bool = False) -> float:
    rel = set(relevant)
    if not rel:
        return 0.0
    if match_any:
        # only the first acceptable tool earns gain; ideal = one relevant item at rank 1
        for i, doc in enumerate(retrieved[:k], start=1):
            if doc in rel:
                return 1.0 / math.log2(i + 1)
        return 0.0
    dcg = sum(1.0 / math.log2(i + 1) for i, doc in enumerate(retrieved[:k], start=1) if doc in rel)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(rel), k) + 1))
    return dcg / idcg


def full_coverage_at_k(retrieved: Sequence[str], relevant: Sequence[str], k: int) -> float:
    """1 if every required tool is in the top k (reported for multi-tool queries)."""
    return 1.0 if set(relevant) <= set(retrieved[:k]) else 0.0


def retrieval_metrics(retrieved: Sequence[str], relevant: Sequence[str], ks: Sequence[int], match_any: bool) -> dict[str, float]:
    out: dict[str, float] = {"rr": reciprocal_rank(retrieved, relevant)}
    for k in ks:
        out[f"recall@{k}"] = recall_at_k(retrieved, relevant, k, match_any)
        out[f"ndcg@{k}"] = ndcg_at_k(retrieved, relevant, k, match_any)
        out[f"coverage@{k}"] = 1.0 if match_any and out[f"recall@{k}"] else full_coverage_at_k(retrieved, relevant, k)
    return out


# --------------------------------------------------------------------------- agent level
def tool_accuracy(chosen: Sequence[str], relevant: Sequence[str], match_any: bool) -> float:
    """1 if the agent called the correct tool(s): any acceptable one for ambiguous
    queries, all required ones otherwise."""
    ch = set(chosen)
    if match_any:
        return 1.0 if ch & set(relevant) else 0.0
    return 1.0 if set(relevant) <= ch else 0.0


def args_valid(arguments: dict[str, Any], schema: dict[str, Any]) -> bool:
    try:
        jsonschema.validate(arguments, schema)
        return True
    except jsonschema.ValidationError:
        return False
    except jsonschema.SchemaError:
        return False


def _norm(v: Any) -> str:
    return str(v).strip().lower().replace("_", " ")


def value_matches(expected: Any, actual: Any) -> bool:
    """Lenient comparison: numbers by value, strings by case-insensitive containment."""
    if actual is None:
        return False
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        try:
            return abs(float(actual) - float(expected)) < 1e-6
        except (TypeError, ValueError):
            return False
    if isinstance(expected, list):
        acts = actual if isinstance(actual, list) else [actual]
        return all(any(value_matches(e, a) for a in acts) for e in expected)
    e, a = _norm(expected), _norm(actual)
    return bool(e) and (e in a or (len(a) >= 3 and a in e))


def expected_args_match(expected: dict[str, Any], actual: dict[str, Any]) -> bool:
    return all(value_matches(v, actual.get(k)) for k, v in expected.items())
