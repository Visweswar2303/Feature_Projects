"""FastAPI: /combine (one chain), /compare (all four). Guardrail: context-overflow routing
(in stuff) + injection scan on document content (README §9)."""
from __future__ import annotations
import re
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from .chains import CHAINS, stuff, map_reduce, refine, map_rerank

app = FastAPI(title="Document Chains Comparison", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class CombineRequest(BaseModel):
    docs: list[str]
    chain: str = "map_reduce"
    query: str = ""


class CompareRequest(BaseModel):
    docs: list[str]
    query: str = ""


def _check(docs: list[str]):
    for d in docs:
        low = d.lower()
        for pat in _INJECTION:
            if re.search(pat, low):
                raise HTTPException(422, "guardrail: injection pattern in document")


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "extractive",
            "chains": list(CHAINS.keys())}


@app.post("/combine")
def combine(req: CombineRequest):
    _check(req.docs)
    fn = CHAINS.get(req.chain)
    if not fn:
        raise HTTPException(400, f"unknown chain: {req.chain}")
    t0 = time.time()
    res = fn(req.docs, req.query) if req.chain == "map_rerank" else fn(req.docs)
    res["latency_ms"] = round((time.time() - t0) * 1000, 1)
    return res


@app.post("/compare")
def compare(req: CompareRequest):
    _check(req.docs)
    out = {}
    for name in CHAINS:
        t0 = time.time()
        res = CHAINS[name](req.docs, req.query) if name == "map_rerank" else CHAINS[name](req.docs)
        res["latency_ms"] = round((time.time() - t0) * 1000, 1)
        out[name] = res
    return {"per_chain": out}
