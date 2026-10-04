import math

import pytest

from eval.metrics import (
    args_valid,
    expected_args_match,
    full_coverage_at_k,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank,
    retrieval_metrics,
    tool_accuracy,
    value_matches,
)


def test_recall_single_and_multi():
    assert recall_at_k(["a", "b", "c"], ["b"], 1) == 0.0
    assert recall_at_k(["a", "b", "c"], ["b"], 2) == 1.0
    assert recall_at_k(["a", "b", "c"], ["a", "c", "z"], 3) == pytest.approx(2 / 3)


def test_recall_match_any_for_ambiguous():
    assert recall_at_k(["x", "b"], ["a", "b", "c"], 2, match_any=True) == 1.0
    assert recall_at_k(["x", "y"], ["a", "b"], 2, match_any=True) == 0.0


def test_reciprocal_rank():
    assert reciprocal_rank(["a", "b", "c"], ["c"]) == pytest.approx(1 / 3)
    assert reciprocal_rank(["a", "b"], ["z"]) == 0.0
    assert reciprocal_rank(["a", "b"], ["b", "a"]) == 1.0  # first correct tool


def test_ndcg_perfect_and_imperfect():
    assert ndcg_at_k(["a", "b"], ["a", "b"], 5) == pytest.approx(1.0)
    # one relevant at rank 2 of 1 relevant: 1/log2(3)
    assert ndcg_at_k(["x", "a"], ["a"], 5) == pytest.approx(1 / math.log2(3))
    # two relevant, one found at rank 1: dcg=1, idcg=1+1/log2(3)
    assert ndcg_at_k(["a", "x"], ["a", "b"], 2) == pytest.approx(1 / (1 + 1 / math.log2(3)))
    assert ndcg_at_k(["x"], ["a"], 1) == 0.0


def test_ndcg_match_any_uses_first_hit_only():
    assert ndcg_at_k(["a", "b"], ["a", "b"], 5, match_any=True) == 1.0
    assert ndcg_at_k(["x", "b"], ["a", "b"], 5, match_any=True) == pytest.approx(1 / math.log2(3))


def test_full_coverage():
    assert full_coverage_at_k(["a", "b", "c"], ["a", "c"], 3) == 1.0
    assert full_coverage_at_k(["a", "b", "c"], ["a", "c"], 2) == 0.0


def test_retrieval_metrics_keys():
    m = retrieval_metrics(["a", "b"], ["b"], [1, 5], match_any=False)
    assert set(m) == {"rr", "recall@1", "ndcg@1", "coverage@1", "recall@5", "ndcg@5", "coverage@5"}
    assert m["recall@1"] == 0.0 and m["recall@5"] == 1.0


def test_tool_accuracy():
    assert tool_accuracy(["a", "b"], ["a", "b"], False) == 1.0
    assert tool_accuracy(["a"], ["a", "b"], False) == 0.0
    assert tool_accuracy(["x", "b"], ["a", "b"], True) == 1.0


def test_args_valid():
    schema = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}
    assert args_valid({"n": 3}, schema)
    assert not args_valid({"n": "3"}, schema)
    assert not args_valid({}, schema)


def test_value_matching_is_lenient_but_not_sloppy():
    assert value_matches("Bengaluru", "bengaluru")
    assert value_matches("thursday", "Thursday")
    assert value_matches(50, "50.0")
    assert not value_matches(50, 500)
    assert value_matches("USD", "usd")
    assert not value_matches("INR", "USD")
    assert expected_args_match({"city": "pune", "days": 5}, {"city": "Pune", "days": 5})
    assert not expected_args_match({"city": "pune"}, {"city": "Mumbai"})
