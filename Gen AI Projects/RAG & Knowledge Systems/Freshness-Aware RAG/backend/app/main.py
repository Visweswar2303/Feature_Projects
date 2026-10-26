"""FastAPI Freshness-Aware RAG: /ingest (timestamped+trusted doc), /ask (recency+trust
rerank → conflict detection → dated-citation answer). Guardrails: staleness gate (refuse/flag
when best evidence older than threshold), trust floor, conflict disclosure, injection scan."""
from __future__ import annotations
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .retrieval import index
from .embedding import embedding_mode, tokenize

app = FastAPI(title="Freshness-Aware RAG", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class IngestRequest(BaseModel):
    content: str
    source: str
    trust: float = 0.8
    effective_date: str              # YYYY-MM-DD


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


def _detect_conflict(hits: list[dict]) -> dict | None:
    """Heuristic: if top-2 hits are similar topic but mention different numbers, flag."""
    if len(hits) < 2:
        return None
    nums = lambda s: set(re.findall(r"\b\d[\d,.]*\b", s))
    a, b = hits[0], hits[1]
    na, nb = nums(a["content"]), nums(b["content"])
    shared_topic = len(set(tokenize(a["content"])) & set(tokenize(b["content"]))) > 3
    if shared_topic and na and nb and na != nb:
        newest = a if a["age_days"] <= b["age_days"] else b
        return {"sources": [a["source"], b["source"]],
                "preferred": newest["source"], "reason": "newest-trusted preferred"}
    return None


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "offline-fallback",
            "embeddings": embedding_mode(), "docs": len(index._docs)}


@app.post("/ingest")
def ingest(req: IngestRequest):
    index.add(req.content, req.source, req.trust, req.effective_date)
    return {"status": "indexed", "source": req.source, "effective_date": req.effective_date}


@app.post("/ask")
def ask(req: AskRequest):
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")

    hits = index.search(req.question)
    q_terms = {t for t in low.split() if len(t) > 3}
    if not hits or (q_terms and hits[0]["overlap"] < 0.10):
        return {"answer": "I couldn't find relevant, trusted information.", "refused": True,
                "citations": [], "conflicts": []}

    top = hits[0]
    warnings = []
    # staleness gate
    if top["age_days"] > settings.freshness_threshold_days:
        warnings.append(f"stale: best evidence is {top['age_days']} days old")

    conflict = _detect_conflict(hits)
    conflicts = [conflict] if conflict else []

    answer = top["content"]
    freshness = "fresh" if top["age_days"] <= settings.freshness_threshold_days else "possibly outdated"
    return {
        "answer": f"{answer} (as of {top['effective_date']})",
        "refused": False, "freshness": freshness, "warnings": warnings, "conflicts": conflicts,
        "citations": [{"source": h["source"], "date": h["effective_date"], "trust": h["trust"],
                       "age_days": h["age_days"], "score": h["final_score"]} for h in hits],
    }
