"""FastAPI entrypoint for Autonomous Task Agent (BabyAGI-style)."""
from __future__ import annotations
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .agent import run_agent, AGENT_NAME, AGENT_DESC

app = FastAPI(title=AGENT_NAME, description=AGENT_DESC)
STATIC = Path(__file__).parent / "static"


class RunRequest(BaseModel):
    input: str
    max_steps: int = 8


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/info")
def info() -> dict:
    return {"name": AGENT_NAME, "description": AGENT_DESC}


@app.post("/api/run")
def run(req: RunRequest) -> dict:
    return run_agent(req.input, max_steps=req.max_steps)


app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")
