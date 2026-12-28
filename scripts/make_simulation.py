"""Record real pipeline traces for the offline simulation page (simulation/index.html).

    python -m scripts.make_simulation

For each demo scenario this runs the real retrieval pipeline over all 500 tools, the real
MCP tool servers (in-memory, sandboxed) and the real token counter, and writes the results to
simulation/data.js. The LLM's choices (search text, arguments) are scripted from the
labelled queries, so the page needs no API key, GPU or network connection.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("TOOLRET_SANDBOX", str(ROOT / "results" / "sim_sandbox"))

from agents.mcp_client import MultiServerClient
from core.config import load_config
from core.data import load_tools
from core.tokens import count_tokens, count_tools_tokens
from registry.core import META_TOOLS
from retrieval.pipeline import RetrievalPipeline
from retrieval.text import short_description
from servers.state import reset_all

CONFIG = "hybrid_rerank_expansion"
OUT = ROOT / "simulation" / "data.js"
TOP = 8

# (id, user request, ground truth, [(search text, tool_id, arguments), ...])
SCENARIOS = [
    ("q_001", "What classes do I have on Thursday? I'm in section B.", "single",
     [("classes I have on Thursday for section B", "timetable.get_classes_for_day", {"day": "thursday", "section": "B"})]),
    ("demo_fx", "Convert 50 dollars to rupees", "single",
     [("convert 50 dollars to rupees", "utility.convert_currency", {"amount": 50, "from_currency": "USD", "to_currency": "INR"})]),
    ("q_026", "What's the weather in Bengaluru tomorrow?", "single",
     [("weather forecast for tomorrow in a city", "utility.get_weather_forecast", {"city": "Bengaluru", "days": 1})]),
    ("q_006", "When can I catch Dr. Meera Rao to clear my doubts?", "single",
     [("when is a professor available to meet students", "timetable.get_faculty_office_hours", {"faculty_name": "Meera Rao"})]),
    ("q_018", "Remind me to finish the OS assignment by Friday, it's high priority", "single",
     [("add a to-do item with a deadline and priority", "tasks.create_task",
       {"title": "Finish the OS assignment", "due": "friday", "priority": "high", "subject": "OS"})]),
    ("q_075", "What's the weather in Mysuru tomorrow, and convert 200 USD to INR for the trip", "multi",
     [("weather forecast for tomorrow in Mysuru", "utility.get_weather_forecast", {"city": "Mysuru", "days": 1}),
      ("convert US dollars to Indian rupees", "utility.convert_currency", {"amount": 200, "from_currency": "USD", "to_currency": "INR"})]),
    ("q_079", "Find a free period on Friday and schedule a study group meeting then", "multi",
     [("find free periods in my timetable on Friday", "timetable.find_free_slots", {"day": "friday"}),
      ("schedule a meeting in my calendar", "timetable.schedule_calendar_event", "FROM_PREV")]),
    ("q_102", "Check when the sun comes up in Bengaluru tomorrow and add a task to go for a morning run", "multi",
     [("sunrise time in Bengaluru tomorrow", "utility.get_sunrise_sunset", {"city": "Bengaluru", "date": "tomorrow"}),
      ("add a task to my to-do list", "tasks.create_task", {"title": "Go for a morning run", "due": "tomorrow"})]),
]


def ranked(res, key: str) -> list[str]:
    rows = [r for r in res.results if key in r.components]
    return [r.tool_id for r in sorted(rows, key=lambda r: r.components[key])]


def first_free_slot(text: str) -> dict:
    data = json.loads(text)
    slots = data.get("free_slots") or data.get("slots") or []
    s = slots[0] if slots else "14:00"
    if isinstance(s, dict):
        s = s.get("start") or s.get("from") or "14:00"
    start = str(s).replace("–", "-").split("-")[0].strip()[:5]
    return {"title": "Study group meeting", "date": "friday", "start_time": start, "duration_minutes": 60}


async def main() -> None:
    cfg = load_config(CONFIG)
    tools = load_tools()
    by_id = {t.tool_id: t for t in tools}
    pipe = RetrievalPipeline(cfg["retrieval"], tools)
    pipe.search("warm up", k=5)
    spec = (cfg.get("tokens") or {}).get("tokenizer", "tiktoken:cl100k_base")

    all_schemas = [t.openai_schema() for t in tools]
    corpus = [{"id": t.tool_id, "server": t.server, "source": t.source} for t in tools]
    meta_tokens = count_tools_tokens(list(META_TOOLS), spec)

    scenarios = []
    reset_all()
    async with MultiServerClient("memory") as ex:
        for qid, text, qtype, steps in SCENARIOS:
            out_steps, loaded, prev = [], [], None
            for search_text, tool_id, args in steps:
                full = pipe._search_once(search_text, 50)  # every stage's scores for the animation
                final = pipe.search(search_text, k=5)
                if args == "FROM_PREV":
                    args = first_free_slot(prev)
                res = await ex.call(tool_id, args)
                prev = res.text
                loaded.append(by_id[tool_id].openai_schema())
                comps = {r.tool_id: r.components for r in full.results}
                ids = list(dict.fromkeys(ranked(full, "bm25_rank")[:TOP] + ranked(full, "dense_bge_rank")[:TOP] + full.ids[:TOP] + final.ids))
                out_steps.append({
                    "search": search_text,
                    "tool": tool_id,
                    "args": args,
                    "bm25": ranked(full, "bm25_rank")[:TOP],
                    "dense": ranked(full, "dense_bge_rank")[:TOP],
                    "rrf": sorted(comps, key=lambda t: -comps[t].get("rrf_score", 0))[:TOP],
                    "final": final.ids,
                    "scores": {t: {k: round(float(v), 4) for k, v in comps.get(t, {}).items()} for t in ids},
                    "rank": final.ids.index(tool_id) + 1 if tool_id in final.ids else None,
                    "timings": {k: round(v, 1) for k, v in full.timings_ms.items()},  # first (uncached) call
                    "schema": by_id[tool_id].openai_schema(),
                    "ok": res.ok,
                    "executed": res.executed,
                    "result": res.text,
                    "tokens_after": meta_tokens + count_tools_tokens(loaded, spec),
                })
                print(f"{qid}: {tool_id} rank={out_steps[-1]['rank']} ok={res.ok}")
            scenarios.append({
                "id": qid, "text": text, "type": qtype, "steps": out_steps,
                "retrieval_tool_tokens": meta_tokens + count_tools_tokens(loaded, spec),
                "user_tokens": count_tokens(text, spec),
            })

    descs = {t.tool_id: short_description(t.description, 14) for t in tools}
    payload = {
        "config": CONFIG,
        "n_tools": len(tools),
        "baseline_tool_tokens": count_tools_tokens(all_schemas, spec),
        "meta_tool_tokens": meta_tokens,
        "meta_tools": META_TOOLS,
        "corpus": corpus,
        "descs": descs,
        "scenarios": scenarios,
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("window.SIM = " + json.dumps(payload, ensure_ascii=False) + ";\n", encoding="utf-8")
    print("wrote", OUT, f"{OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    asyncio.run(main())
