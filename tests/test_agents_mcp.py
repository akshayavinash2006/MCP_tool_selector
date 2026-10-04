"""End-to-end plumbing over real MCP sessions, using BM25-only retrieval and the mock LLM
(no model downloads). The stdio test spawns real server subprocesses."""

import asyncio
import json

import pytest

from agents.baseline_agent import BaselineAgent
from agents.dynamic_agent import DynamicAgent
from agents.llm import MockLLM
from agents.mcp_client import MultiServerClient, RegistryClient
from core.data import load_tools

BM25 = ["retrieval.rankers=[bm25]"]


def _by_id():
    return {t.tool_id: t for t in load_tools()}


def test_registry_meta_tools_and_proxy_in_memory(sandbox):
    async def go():
        async with RegistryClient("hybrid_rrf", transport="memory", overrides=BM25) as reg:
            names = [t["function"]["name"] for t in await reg.list_tools()]
            assert names == ["search_tools", "load_tool"]
            res = json.loads((await reg.call("search_tools", {"query": "convert an amount of money to another currency", "k": 5})).text)
            hits = [r["name"] for r in res["results"]]
            assert "utility__convert_currency" in hits
            assert set(res["results"][0]) == {"name", "server", "short_description", "score"}
            loaded = await reg.call("load_tool", {"name": "utility__convert_currency"})
            assert json.loads(loaded.text)["server"] == "weather-currency"
            assert "utility__convert_currency" in [t["function"]["name"] for t in await reg.list_tools()]
            out = await reg.call("utility__convert_currency", {"amount": 10, "from_currency": "USD", "to_currency": "INR"})
            assert out.ok and "835" in out.text
            bad = await reg.call("load_tool", {"name": "does_not_exist"})
            assert not bad.ok

    asyncio.run(go())


def test_dynamic_agent_mock_llm_completes_task(sandbox):
    async def go():
        async with RegistryClient("hybrid_rrf", transport="memory", overrides=BM25) as reg:
            agent = DynamicAgent(MockLLM({"model": "mock"}), _by_id(), reg)
            trace = await agent.run("Convert currency: 50 USD to INR", scope=None)
            assert [c.name for c in trace.calls][:2] == ["search_tools", "load_tool"]
            assert trace.chosen_tools == ["utility.convert_currency"]
            assert trace.domain_calls[0].ok and trace.domain_calls[0].args_valid
            assert "utility.convert_currency" in trace.retrieved_tools

    asyncio.run(go())


def test_scope_restricts_search(sandbox):
    async def go():
        async with RegistryClient("hybrid_rrf", transport="memory", overrides=BM25) as reg:
            await reg.admin("set_scope", tool_ids=["utility.get_weather_forecast", "gmail.send_email"])
            res = json.loads((await reg.call("search_tools", {"query": "weather tomorrow"})).text)
            assert {r["name"] for r in res["results"]} <= {"utility__get_weather_forecast", "gmail__send_email"}

    asyncio.run(go())


def test_baseline_agent_mock(sandbox):
    async def go():
        tools = _by_id()
        async with MultiServerClient("memory") as ex:
            agent = BaselineAgent(MockLLM({"model": "mock"}), tools, ex)
            trace = await agent.run("What's the air quality in Delhi?", ["utility.get_air_quality", "gmail.send_email", "tasks.create_task"])
            assert trace.chosen_tools == ["utility.get_air_quality"]
            assert trace.domain_calls[0].ok
            assert trace.tool_context_tokens > 0

    asyncio.run(go())


@pytest.mark.slow
def test_stdio_servers_list_and_execute(sandbox):
    async def go():
        async with MultiServerClient("stdio") as client:
            tools = await client.list_tools("timetable")
            assert "get_classes_for_day" in {t.name for t in tools}
            res = await client.call("timetable.get_classes_for_day", {"day": "tuesday", "section": "A"})
            assert res.ok and "Computer Networks" in res.text
            mock = await client.call("travel.search_flights", {"origin": "BLR", "destination": "DEL", "departure_date": "2026-10-10"})
            assert mock.ok and not mock.executed

    asyncio.run(go())


@pytest.mark.slow
def test_registry_over_stdio(sandbox):
    async def go():
        async with RegistryClient("hybrid_rrf", transport="stdio", overrides=BM25) as reg:
            agent = DynamicAgent(MockLLM({"model": "mock"}), _by_id(), reg)
            trace = await agent.run("What is the air quality index in Delhi?")
            assert trace.chosen_tools == ["utility.get_air_quality"] and trace.domain_calls[0].ok

    asyncio.run(go())
