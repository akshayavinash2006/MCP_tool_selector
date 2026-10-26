"""FastAPI app: JSON endpoints under /api, result figures under /figures, and the built
React app (web/dist) at / when present."""

from __future__ import annotations

import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api import service
from core.env import load_dotenv
from core.paths import RESULTS, ROOT

load_dotenv()
app = FastAPI(title="Tool retrieval demo API")
_tasks: set[asyncio.Task] = set()


class RunBody(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    retrieval_config: str = service.RETRIEVAL_CONFIGS[0]
    llm_config: str = "llm_groq"
    tool_count: int = service.DEFAULT_TOOL_COUNT
    k: int = 5
    run_baseline: bool = True


@app.get("/api/options")
def get_options():
    return service.options()


@app.post("/api/runs", status_code=202)
async def start_run(body: RunBody):
    try:
        job = service.create_job(service.RunRequest(**body.model_dump()))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    task = asyncio.create_task(service.run_job(job))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return job.to_dict()


@app.get("/api/runs/{job_id}")
def get_run(job_id: str):
    job = service.JOBS.get(job_id)
    if job is None:
        raise HTTPException(404, "unknown run id")
    return job.to_dict()


@app.get("/api/results")
def get_results():
    return service.results()


if (RESULTS / "figures").exists():
    app.mount("/figures", StaticFiles(directory=RESULTS / "figures"), name="figures")

_DIST = ROOT / "web" / "dist"
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        # client-side routes (/results etc.) all serve index.html
        file = (_DIST / path).resolve()
        if path and file.is_file() and file.is_relative_to(_DIST.resolve()):
            return FileResponse(file)
        return FileResponse(_DIST / "index.html")
