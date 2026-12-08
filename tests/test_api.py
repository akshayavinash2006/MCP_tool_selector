"""Web API: options, a full demo run with the mock LLM over BM25 (no model downloads), results."""

import time

import pytest


@pytest.fixture()
def client(sandbox):
    from fastapi.testclient import TestClient

    from api.main import app

    with TestClient(app) as c:
        yield c


def test_options(client):
    o = client.get("/api/options").json()
    assert "llm_groq" in [c["name"] for c in o["llm_configs"]]
    assert o["tool_counts"] == [20, 30, 40, 50]
    assert all(p["ground_truth"] for p in o["presets"])


def test_run_rejects_bad_input(client):
    assert client.post("/api/runs", json={"query": "hi", "tool_count": 0}).status_code == 400
    assert client.post("/api/runs", json={"query": "hi", "llm_config": "nope"}).status_code == 400
    assert client.get("/api/runs/missing").status_code == 404


def test_legacy_tool_counts_are_snapped():
    from api.service import normalize_tool_count

    assert [normalize_tool_count(n) for n in (10, 20, 25, 34, 50, 100, 500)] == [20, 20, 30, 30, 50, 50, 50]


def test_demo_scope_keeps_hard_negatives_and_reachable_tools():
    from api.service import demo_scope, ground_truth, pipeline

    pipe, _ = pipeline("bm25")
    trap = "Write an email to the HOD but don't send it yet, it's about extending the synopsis deadline"
    gt = ground_truth(trap)
    scope = demo_scope(trap, gt, 20, pipe)
    assert len(scope) == 20 and set(gt) <= set(scope) and "gmail.send_email" in scope

    free = demo_scope("Email my professor that I'll be late", None, 30, pipe)
    assert len(free) == 30 and any(t.startswith("gmail.") for t in free)


def test_run_end_to_end_with_mock_llm(client):
    body = {"query": "Convert 50 USD to INR", "retrieval_config": "bm25", "llm_config": "llm_mock", "tool_count": 50, "k": 5}
    run = client.post("/api/runs", json=body).json()
    deadline = time.time() + 60
    while run["status"] not in ("done", "error") and time.time() < deadline:
        time.sleep(0.2)
        run = client.get(f"/api/runs/{run['id']}").json()
    assert run["status"] == "done", run["error"]
    assert run["ground_truth"] == ["utility.convert_currency"]
    assert run["baseline"]["prompt_tokens"] >= 0 and run["dynamic"]["calls"]
    assert run["search"]["per_search"], "the retrieval agent should have searched"


def test_results(client):
    r = client.get("/api/results").json()
    assert set(r) == {"tables", "agent", "report_md", "figures"}
