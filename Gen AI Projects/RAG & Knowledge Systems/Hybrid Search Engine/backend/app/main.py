"""FastAPI service: /index, /search (lexical|dense|hybrid), /compare (all modes).
Input guardrails: query length + injection scan on the search query (README §9)."""
from __future__ import annotations
import re
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .retrieval import index
from .embedding import embedding_mode

app = FastAPI(title="Hybrid Search Engine", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class IndexDoc(BaseModel):
    id: str | None = None
    content: str
    metadata: dict = {}


class IndexRequest(BaseModel):
    documents: list[IndexDoc]


class FusionCfg(BaseModel):
    method: str = "rrf"            # rrf | weighted
    rrf_k: int = 60


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    k: int = 10
    mode: str = "hybrid"          # lexical | dense | hybrid
    fusion: FusionCfg = FusionCfg()
    rerank: bool = True
    filters: dict | None = None


def _check_query(q: str):
    low = q.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "query guardrail: injection pattern")


@app.get("/health")
def health():
    return {"status": "ok", "embeddings": embedding_mode()}


@app.post("/index")
def do_index(req: IndexRequest):
    n = index.index([d.model_dump() for d in req.documents])
    return {"indexed": n}


@app.post("/search")
def search(req: SearchRequest):
    _check_query(req.query)
    t0 = time.time()
    results = index.search(req.query, req.k, req.mode, req.fusion.method, req.rerank, req.filters)
    return {"results": results, "timing_ms": {"total": round((time.time() - t0) * 1000, 1)},
            "mode": req.mode, "fusion": req.fusion.method, "rerank": req.rerank}


@app.post("/compare")
def compare(req: SearchRequest):
    """Run all three modes on the same query for side-by-side ablation (README §8.6)."""
    _check_query(req.query)
    out = {}
    for mode in ("lexical", "dense", "hybrid"):
        out[mode] = index.search(req.query, req.k, mode, req.fusion.method, req.rerank, req.filters)
    return {"query": req.query, "per_mode": out}
