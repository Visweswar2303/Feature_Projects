"""FastAPI app wiring the full pipeline (README §10 sequence):
input guardrails → hybrid retrieve + rerank → refusal gate → generate →
output guardrails (faithfulness, citations, PII) → response."""
from __future__ import annotations
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .models import (IngestRequest, IngestResponse, QueryRequest, QueryResponse,
                     Citation, RetrievedChunk)
from .retrieval import index
from . import guardrails as G
from .generation import generate
from .embedding import tokenize, embedding_mode

app = FastAPI(title="Enterprise Document Q&A", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

REFUSAL = "I couldn't find this in the knowledge base."


@app.get("/health")
def health():
    return {
        "status": "ok",
        "llm": "claude-api" if settings.llm_api_key else "extractive-fallback",
        "embeddings": embedding_mode(),
    }


@app.post("/ingest", response_model=IngestResponse)
def ingest(req: IngestRequest):
    doc_id = req.document_id or ("d_" + uuid.uuid4().hex[:8])
    n = index.add_document(doc_id, req.title, req.content, req.department, req.access_level)
    return IngestResponse(document_id=doc_id, chunks_indexed=n)


@app.delete("/documents/{document_id}")
def delete_document(document_id: str):
    removed = index.delete_document(document_id)
    if removed == 0:
        raise HTTPException(404, "document not found")
    return {"deleted_chunks": removed}


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    trace_id = "t_" + uuid.uuid4().hex[:8]

    # 1) input guardrails
    try:
        G.check_input(req.question)
    except G.GuardrailError as e:
        raise HTTPException(422, f"input guardrail: {e.reason}")

    # 2) retrieve + rerank (ACL filter applied inside the retriever)
    chunks = index.search(req.question, req.filters.department, req.filters.access_level_max)

    # 3) refusal gate — low confidence → refuse rather than guess.
    # Two signals: rerank score floor, AND a lexical-overlap floor so an unrelated
    # query to a tiny corpus (weak-embedding edge case) still refuses.
    overlap = _query_overlap(req.question, chunks[0]["content"]) if chunks else 0.0
    if (not chunks
            or chunks[0]["score_rerank"] < settings.refusal_threshold
            or overlap < 0.10):
        return QueryResponse(answer=REFUSAL, refused=True, trace_id=trace_id,
                             retrieved=_to_retrieved(chunks))

    # 4) generate grounded answer
    answer = generate(req.question, chunks)

    # 5) output guardrails
    context = " ".join(c["content"] for c in chunks)
    faith = G.faithfulness_score(answer, context)
    answer = G.redact_pii(answer)

    if faith < settings.faithfulness_threshold or answer.strip() == REFUSAL:
        return QueryResponse(answer=REFUSAL, refused=True, faithfulness=round(faith, 3),
                             trace_id=trace_id, retrieved=_to_retrieved(chunks))

    citations = [{
        "n": i + 1, "document_id": c["document_id"], "title": c["title"],
        "page": c["page"], "section": c["section"],
        "snippet": (c["content"][:160] + "…") if len(c["content"]) > 160 else c["content"],
    } for i, c in enumerate(chunks)]
    citations = G.validate_citations(citations, {c["document_id"] for c in chunks})

    return QueryResponse(
        answer=answer, refused=False, faithfulness=round(faith, 3), trace_id=trace_id,
        citations=[Citation(**c) for c in citations], retrieved=_to_retrieved(chunks),
    )


def _query_overlap(question: str, content: str) -> float:
    """Fraction of distinct content-bearing query terms present in the chunk."""
    q = {t for t in tokenize(question) if len(t) > 3}
    if not q:
        return 1.0  # only stopwords -> don't block on overlap
    c = set(tokenize(content))
    return len(q & c) / len(q)


def _to_retrieved(chunks) -> list[RetrievedChunk]:
    return [RetrievedChunk(
        chunk_id=c["chunk_id"], document_id=c["document_id"],
        score_lexical=c["score_lexical"], score_dense=c["score_dense"],
        score_fused=c["score_fused"], score_rerank=c["score_rerank"],
        content=c["content"], department=c["department"], access_level=c["access_level"],
    ) for c in chunks]
