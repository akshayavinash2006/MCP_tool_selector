# Scalable Tool Retrieval for LLM Agents

A retrieval layer that lets an LLM agent use **500 MCP tools** while only ever seeing the
handful it needs, plus the harness that measures it from 10 to 500 tools.

RVCE Experiential Learning (CSE, ACY 2025-26) · Aditya Sridhar (1RV24CS018), Akshay Avinash (1RV24CS027) · Mentor: Dr. Chethana R. Murthy

```
User task ─► LLM agent (starts with 2 meta-tools) ◄──► Registry MCP server ──► Retrieval pipeline
                 │  calls loaded tools (proxied)          search_tools / load_tool     BM25 + dense (bge / e5)
                 ▼                                                                       RRF fusion → cross-encoder rerank
            Tool MCP servers (4 custom FastMCP + 5 open-source ports, sandboxed)          [+ expansion, decomposition, fallback]
                 │
                 ▼
            Evaluation harness (Recall@k, MRR, NDCG, tool accuracy, args validity, task success, tokens, latency)
```

## Setup

Python 3.11+ (developed on 3.13, Windows; works on Linux/Colab).

```bash
python -m venv .venv && . .venv/Scripts/activate      # Linux/macOS: . .venv/bin/activate
pip install -e ".[hf,dev]"                             # add ,wandb for Weights & Biases
```

Notes
* `mcp` is pinned to `<2`: the PRD uses **FastMCP**, which mcp 2.x renamed to `MCPServer`.
* If `import transformers` fails with `torchvision::nms does not exist`, your torchvision does not
  match torch; install the matching build, e.g. `pip install --no-deps torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124` for torch 2.6.
* Models download on first use: `BAAI/bge-base-en-v1.5`, `intfloat/e5-base-v2`, `BAAI/bge-reranker-base`,
  and the agent LLM (default `Qwen/Qwen2.5-3B-Instruct`, ~6 GB, runs on an 8 GB GPU).

### LLM backend

The recommended backend is **Groq** (`configs/llm_groq.yaml`, `qwen/qwen3.8-27b`, about 1 s per call).
Put your key in `.env` at the repo root, which is git-ignored and loaded automatically:

```bash
cp .env.example .env      # then set GROQ_API_KEY=gsk_...
python -m scripts.run_eval --stage agent --config hybrid_rerank_expansion_tuned --llm-config llm_groq --limit 5
```

Free-tier limits are about 8K tokens/min and 1,000 requests/day per model. A dynamic-agent query costs
about 4 calls and 4K tokens, so use `--limit` and `--tool-counts` to fit the daily budget. LLM responses
are cached in `results/cache/llm`, so re-runs are free. Groq (like OpenAI) accepts at most 128 tools per
request, so the all-tools baseline at N = 200 / 500 is recorded as a context overflow.

The local `hf_local` default is slow on an 8 GB GPU. The LLM plus the embedding and rerank models do not
fit, and on Windows the NVIDIA driver silently spills to system RAM (single calls took minutes).
`run_eval` keeps retrieval models on CPU when `hf_local` is used. Also set NVIDIA Control Panel →
*CUDA - Sysmem Fallback Policy* → *Prefer No Sysmem Fallback*, or use `--llm-config llm_qwen_1_5b`.

## Quick start

```bash
python -m scripts.validate_data                 # FR-2/3/11 acceptance checks
python -m scripts.build_index                   # BM25 + FAISS indexes (NFR: < 5 min)
python -m scripts.run_eval --config hybrid_rerank --stage retrieval
python -m pytest -q                             # unit + MCP integration tests
```

## Web app

A React front end (`web/`) on a FastAPI back end (`api/`) has two pages:
- **Compare agents**: run one query through the baseline and the retrieval agent side by side, with
  the tools called, tokens, latency and the retrieved top-k with per-ranker scores.
- **Evaluation results**: charts and tables from `results/`, plus agent runs as they are logged.

```bash
cd web && npm install && npm run build && cd ..   # once (Node 20+)
python -m api                                    # http://127.0.0.1:8000
```

For frontend development, run `python -m api` and `cd web && npm run dev` (http://localhost:5173,
proxies `/api` to :8000). Demo runs use a separate sandbox (`results/demo_sandbox`) and run one at a time.

The Compare page offers **20, 30, 40 or 50 tools** (default 30), not the 10-500 range the evaluation
harness sweeps, so a demo run stays within the Groq free-tier limits above. As a result the demo does not
show the baseline overflowing; for that, see the N = 200 / 500 rows in `results/REPORT.md`. For a labeled
query the demo scope holds the ground-truth tools, then their hard negatives from `data/hard_negatives.json`
(so traps such as *draft vs send* stay in scope), then seeded random distractors. A free-text query has no
ground truth, so the retriever's top hits and their hard negatives come first, then the executable tools.
`/api/runs` maps other `tool_count` values, such as the old 10/100/200/500, to the nearest allowed count.

Reproduce **every table and plot** with one command (writes `results/REPORT.md`, `results/tables/`, `results/figures/`):

```bash
python -m scripts.run_eval --suite full                  # includes agent runs (needs an LLM)
python -m scripts.run_eval --suite full --skip-agent     # everything that needs no LLM
python -m scripts.run_eval --stage report                # rebuild report from logged runs only
```

## Repository layout

```
servers/     custom FastMCP servers (timetable, notes, tasks, weather-currency) + opensource/ ports
             (filesystem, github, fetch, sqlite, gmail). All writes stay in the sandbox; GitHub/fetch/Gmail are mocked.
registry/    Registry MCP server (search_tools, load_tool, proxying, stdio + HTTP), core logic, in-process adapter
retrieval/   bm25.py, dense.py, fusion.py, rerank.py, expand.py, decompose.py, pipeline.py
agents/      llm.py (hf_local / ollama / openai_compat / mock + cache), mcp_client.py, baseline_agent.py, dynamic_agent.py
data/        tools.json (500), queries.json (120), hard_negatives.json (37 pairs), schema/
scripts/     build_corpus, gen_queries, verify_queries, expand_tools, build_index, tune_dev, run_eval, validate_data, make_configs
configs/     one YAML per experiment (inherits configs/_defaults.yaml); suites/ lists the experiment grid
eval/        metrics.py, subsets.py, retrieval_eval.py, agent_eval.py, token_eval.py, report.py, plots.py
api/         FastAPI backend for the web app (demo runs, results)
web/         React + Vite + Tailwind front end
tests/       metrics, fusion, data, servers, registry + agents over real MCP sessions (stdio and in-memory)
```

## Components

### Tool servers (FR-1)
| Server | Tools |
|---|---|
| `rvce-timetable` | get_classes_for_day, get_next_class, find_free_slots, get_course_info, get_exam_schedule, get_faculty_office_hours, schedule_calendar_event, list_calendar_events |
| `rvce-notes` | search_notes, read_note, create_note, list_notes, append_to_note, delete_note |
| `rvce-tasks` | create_task, list_tasks, get_tasks_due, complete_task, update_task, delete_task, set_reminder |
| `weather-currency` | get_current_weather, get_weather_forecast, get_air_quality, get_sunrise_sunset, convert_currency, get_exchange_rate |
| open-source ports | filesystem (11), github (14, mocked), fetch (1, offline unless `TOOLRET_ALLOW_NETWORK=1`), sqlite (6), gmail (7, mocked) |

Run any server over stdio: `python -m servers.timetable_server`. State lives under `$TOOLRET_SANDBOX`
(default `data/sandbox/`) and is reset between evaluation queries; the reference date is fixed by
`TOOLRET_TODAY` (default 2026-09-29) so results are reproducible.

### Corpus and queries (FR-2, FR-3, FR-11)
* `python -m scripts.build_corpus` assembles 500 tools: 27 custom + 39 open-source (introspected from the servers),
  175 registry/ToolBench-style definitions, 259 synthetic distractors (24 hand-made near-duplicates + seeded templates;
  `--distractors llm` generates them with the LLM instead). Existing expansion queries are preserved.
* `data/hard_negatives.json`: 37 confusable pairs (13 among real tools, 24 synthetic), e.g. `send_email` vs `send_email_draft`.
* `python -m scripts.gen_queries seed|generate|add-candidates|check`: 120 queries (60% single, 25% multi, 15% ambiguous),
  stratified 30/70 dev/test split, paraphrase rule enforced (no tool names copied).
* **Verification is the team's job**: all queries start `verified: false`. Use
  `python -m scripts.verify_queries sample --frac 0.4`, then `review --reviewer aditya`, `review --reviewer akshay`,
  `resolve` (disagreements resolved interactively and logged to `data/verification/log.jsonl`).

### Retrieval (FR-4 … FR-7, FR-13, FR-14, FR-15)
| Config | Stages |
|---|---|
| `bm25` | BM25 (k1 1.5, b 0.75, snake/camelCase split) over name + description + parameter names |
| `dense_bge`, `dense_e5` | sentence-transformers → FAISS `IndexFlatIP` on normalized vectors (e5 uses `query:`/`passage:`) |
| `hybrid_rrf` | BM25 + dense, 50 candidates each, RRF k = 60 |
| `hybrid_rerank` | hybrid_rrf top-30 → `BAAI/bge-reranker-base` |
| `*_expansion` | 3-5 synthetic queries per tool (`scripts/expand_tools.py`), multi-vector for dense, appended for BM25 |
| `*_decompose` | split multi-tool requests into ≤ 3 subtasks (heuristic or LLM), retrieve each, merge by RRF |
| `*_fallback` | if top confidence < threshold (tuned on dev), reformulate once and retry with k × 2; a failed tool call also widens the next search |
| `ablation_no_*` | remove one component from `hybrid_rerank_expansion` |

CLI search: `python -m scripts.search "convert 50 dollars to rupees" --method hybrid --rerank`.

### Registry MCP server (FR-8, FR-19)
```bash
python -m registry.server --config hybrid_rerank_expansion                      # stdio
python -m registry.server --config hybrid_rerank_expansion --transport http --port 8765   # http://127.0.0.1:8765/mcp
```
`search_tools(query, k=5)` → `[{name, server, short_description, score}]`; `load_tool(name)` → `{name, description, input_schema, server}`.
Loaded tools are added to the server's tool list (it emits `notifications/tools/list_changed`) and calls to them
are proxied to the owning MCP server, so any MCP client can use the registry. Claude Desktop example:
```json
{"mcpServers": {"tool-registry": {"command": "C:/path/to/.venv/Scripts/python.exe",
  "args": ["-m", "registry.server", "--config", "hybrid_rerank_expansion"], "cwd": "C:/path/to/MCP_tool"}}}
```

### Agents (FR-9, FR-10)
* `baseline_all`: all N schemas in the prompt; calls go directly to the servers over stdio.
* dynamic agent (`meta` mode): only `search_tools` + `load_tool`; search → load → call through the registry over stdio.
  `agent_prefetch` preloads the top-k for the raw request before the first LLM call.
* LLM backends (`llm.provider`): `hf_local` (default, Qwen2.5-3B-Instruct), `ollama`, `openai_compat` (Groq, OpenRouter …), `mock`
  (plumbing tests only). Swap with `--llm-config llm_ollama` etc. All LLM calls are disk-cached (`results/cache/llm`).
  Baseline prompts that exceed the context window are recorded as `context_overflow` failures (a finding, not a crash).

### Evaluation (FR-12, FR-16, FR-18)
* Scaling subsets are nested per query and always contain its ground truth (`eval/subsets.py`).
* Retrieval: Recall@{1,3,5,10}, MRR, NDCG@k, full coverage@k (multi-tool); ambiguous queries count any acceptable tool.
* Agent: tool accuracy, exact tool set, argument validity (JSON Schema), task success (custom servers, checked against
  `expected_args`), prompt tokens (sum and max per call), tool-context tokens, retrieval/total latency, fallback use,
  and failure attribution (retriever vs LLM vs context overflow).
* Tracking: every run writes `results/runs/<run_id>/{config.yaml, rows.jsonl, metrics.json, meta.json}` with the git
  commit hash, and logs to MLflow (`mlflow ui --backend-store-uri sqlite:///results/mlflow.db`) or W&B (`tracking.backend`).
* Tuning happens on the dev split only: `python -m scripts.tune_dev`.

## Results

See `results/REPORT.md` (regenerated by `python -m scripts.run_eval --stage report`).
