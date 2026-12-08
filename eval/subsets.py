"""Nested scaling subsets (eval: N = 10, 50, 100, 200, 500; web demo: N = 20-50).

For every query the N-tool set is its ground-truth tools plus the first N - |gt| other
tools of one fixed, seeded permutation of the corpus. Hence for a given query the sets
are nested (10 is inside 50 is inside 100 ...), always contain every ground-truth tool,
and larger settings only add distractors.

The web demo passes ``distractors`` (the query's hard negatives) so that small scopes still
contain the near-duplicate tools a query can be confused with; eval leaves it empty.
"""

from __future__ import annotations

import random
from collections.abc import Sequence


def global_order(tool_ids: Sequence[str], seed: int = 1234) -> list[str]:
    order = sorted(tool_ids)
    random.Random(seed).shuffle(order)
    return order


def subset_for_query(ground_truth: Sequence[str], n: int, order: Sequence[str],
                     distractors: Sequence[str] = ()) -> list[str]:
    gt = list(dict.fromkeys(ground_truth))
    if n >= len(order):
        return list(order)
    known = set(order)
    head = gt + [t for t in dict.fromkeys(distractors) if t in known and t not in set(gt)][: max(0, n - len(gt))]
    fill = [t for t in order if t not in set(head)][: max(0, n - len(head))]
    return head + fill


def global_subset(n: int, order: Sequence[str], priority: Sequence[str] = ()) -> list[str]:
    """A query-independent N-tool set (demo): priority tools first, then the permutation."""
    pri = [t for t in dict.fromkeys(priority) if t in set(order)]
    rest = [t for t in order if t not in set(pri)]
    return (pri + rest)[:n]
