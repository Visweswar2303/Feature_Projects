"""FastAPI: /run a named LCEL recipe over an input. Guardrail: output-parse validation +
retry/fallback are built into the recipes (README §9)."""
from __future__ import annotations
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from .recipes import RECIPES

app = FastAPI(title="LCEL Chain Cookbook", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class RunRequest(BaseModel):
    recipe: str
    input: dict


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "echo-model",
            "recipes": list(RECIPES.keys())}


@app.post("/run")
def run(req: RunRequest):
    factory = RECIPES.get(req.recipe)
    if not factory:
        raise HTTPException(400, f"unknown recipe: {req.recipe}. Options: {list(RECIPES)}")
    chain = factory()
    t0 = time.time()
    try:
        output = chain.invoke(req.input)
    except Exception as e:
        raise HTTPException(500, f"chain error: {e}")
    return {"recipe": req.recipe, "output": output,
            "latency_ms": round((time.time() - t0) * 1000, 1)}
