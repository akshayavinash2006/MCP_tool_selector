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
    assert o["tool_counts"] == [10, 50, 100, 200, 500]
    assert all(p["ground_truth"] for p in o["presets"])


def test_run_rejects_bad_input(client):
    assert client.post("/api/runs", json={"query": "hi", "tool_count": 7}).status_code == 400
    assert client.post("/api/runs", json={"query": "hi", "llm_config": "nope"}).status_code == 400
    assert client.get("/api/runs/missing").status_code == 404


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
