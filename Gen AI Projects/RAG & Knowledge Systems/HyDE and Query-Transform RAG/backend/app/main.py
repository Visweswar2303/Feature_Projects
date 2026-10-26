"""FastAPI: /index, /search (choose transform), /compare (all transforms side by side).
Guardrails: injection scan; HyDE-leakage guard — the hypothetical doc is a retrieval key
only and is asserted NOT to appear in the returned evidence (README §9)."""
from __future__ import annotations
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .retrieval import index
from .transforms import TRANSFORMS
from .embedding import embedding_mode

app = FastAPI(title="HyDE and Query-Transform RAG", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class IndexDoc(BaseModel):
    title: str
    content: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    transform: str = "hyde"


def _check(q: str):
    low = q.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")


def _leakage_guard(result: dict):
    """HyDE: ensure the hypothetical doc content is not returned AS evidence.
    Evidence = retrieved real docs; the hypothetical doc stays in 'artifacts' only."""
    hypo = result.get("artifacts", {}).get("hypothetical_doc")
    if hypo:
        for r in result["results"]:
            if r["content"].strip() == hypo.strip():
                raise HTTPException(500, "HyDE leakage guard: hypothetical doc leaked into evidence")
    return result


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "offline-fallback",
            "embeddings": embedding_mode(), "docs": len(index._docs)}


@app.post("/index")
def do_index(docs: list[IndexDoc]):
    for d in docs:
        index.add(d.content, d.title)
    return {"indexed": len(docs)}


@app.post("/search")
def search(req: SearchRequest):
    _check(req.query)
    fn = TRANSFORMS.get(req.transform)
    if not fn:
        raise HTTPException(400, f"unknown transform: {req.transform}")
    return _leakage_guard(fn(req.query))


@app.post("/compare")
def compare(req: SearchRequest):
    _check(req.query)
    out = {}
    for name, fn in TRANSFORMS.items():
        res = _leakage_guard(fn(req.query))
        out[name] = {"artifacts": res["artifacts"],
                     "top_ids": [r["id"] for r in res["results"]],
                     "top_titles": [r["title"] for r in res["results"][:3]]}
    return {"query": req.query, "per_transform": out}
