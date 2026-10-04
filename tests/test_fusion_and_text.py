import pytest

from core.data import Tool
from eval.subsets import global_order, subset_for_query
from retrieval.bm25 import BM25Retriever
from retrieval.decompose import heuristic_decompose
from retrieval.fusion import rrf
from retrieval.text import split_identifier, tokenize


def test_rrf_formula():
    fused = dict(rrf([["a", "b"], ["b", "c"]], k=60))
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert fused["a"] == pytest.approx(1 / 61)
    assert fused["c"] == pytest.approx(1 / 62)


def test_rrf_order_and_ties():
    order = [d for d, _ in rrf([["a", "b"], ["b", "a"]], k=60)]
    assert order == ["a", "b"]  # equal scores: stable by first appearance
    assert [d for d, _ in rrf([["a", "b", "c"], ["b", "c"]])][0] == "b"


def test_rrf_weights():
    fused = dict(rrf([["a"], ["b"]], k=0, weights=[2.0, 1.0]))
    assert fused["a"] == 2.0 and fused["b"] == 1.0
    with pytest.raises(ValueError):
        rrf([["a"]], weights=[1.0, 2.0])


def test_split_identifier_and_tokenize():
    assert split_identifier("send_email_draft") == "send email draft"
    assert split_identifier("getWeatherForecast") == "get weather forecast"
    assert tokenize("Please send the email draft!") == ["send", "email", "draft"]
    assert "the" in tokenize("the", stopwords=False)


def _tool(tid, desc):
    return Tool(tool_id=tid, name=tid.split(".")[1], server="s", source="custom", description=desc,
                input_schema={"type": "object", "properties": {}})


def test_bm25_ranks_lexical_match_first():
    tools = [_tool("a.send_email", "Sends an email now."), _tool("b.get_weather", "Weather forecast for a city."),
             _tool("c.convert_currency", "Convert money between currencies.")]
    r = BM25Retriever().fit(tools)
    assert r.search("weather in Pune")[0][0] == "b.get_weather"
    assert r.search("zzz qqq") == []


def test_heuristic_decompose():
    assert heuristic_decompose("Find my DBMS notes and add a task to revise them tonight") == [
        "Find my DBMS notes", "add a task to revise them tonight"]
    assert heuristic_decompose("Show my DBMS and CN notes") == ["Show my DBMS and CN notes"]
    assert len(heuristic_decompose("a b c; d e f; g h i; j k l")) == 3


def test_subsets_are_nested_and_contain_ground_truth():
    ids = [f"t.tool_{i}" for i in range(500)]
    order = global_order(ids, seed=1)
    gt = ["t.tool_7", "t.tool_300"]
    prev: set[str] = set()
    for n in (10, 50, 100, 200, 500):
        s = subset_for_query(gt, n, order)
        assert len(s) == n and set(gt) <= set(s) and prev <= set(s)
        prev = set(s)
