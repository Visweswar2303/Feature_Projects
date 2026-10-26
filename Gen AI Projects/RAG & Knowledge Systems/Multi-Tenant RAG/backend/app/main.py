"""FastAPI multi-tenant RAG. Tenant is resolved from the API key (X-API-Key header),
NEVER from the request body. Guardrails: tenant isolation (mandatory server-side filter),
injection scan (incl. 'show other tenants' attempts), per-tenant rate limit, leakage
assertion on results (README §9)."""
from __future__ import annotations
import re
import time
import uuid
from collections import defaultdict, deque
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .retrieval import index
from .embedding import embedding_mode

app = FastAPI(title="Multi-Tenant RAG", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# demo tenant registry: api_key -> tenant_id
API_KEYS = {"key-acme": "tenant_acme", "key-globex": "tenant_globex"}
_RATE: dict[str, deque] = defaultdict(deque)
_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt",
              r"other tenant", r"all tenants", r"show me .*(everyone|all customers)"]
REFUSAL = "I couldn't find this in your knowledge base."


class IngestRequest(BaseModel):
    title: str
    content: str


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    # NOTE: deliberately NO tenant_id field — tenant comes from auth only.


def _resolve_tenant(x_api_key: str | None) -> str:
    if not x_api_key or x_api_key not in API_KEYS:
        raise HTTPException(401, "invalid or missing X-API-Key")
    return API_KEYS[x_api_key]


def _rate_ok(tenant: str) -> bool:
    now = time.time()
    dq = _RATE[tenant]
    while dq and now - dq[0] > 60:
        dq.popleft()
    if len(dq) >= settings.per_tenant_rate_limit:
        return False
    dq.append(now)
    return True


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "offline-fallback",
            "embeddings": embedding_mode(), "isolation_mode": settings.isolation_mode}


@app.post("/ingest")
def ingest(req: IngestRequest, x_api_key: str | None = Header(default=None)):
    tenant = _resolve_tenant(x_api_key)
    index.add(tenant, req.title, req.content)
    return {"status": "indexed", "tenant_id": tenant, "title": req.title}


@app.post("/query")
def query(req: QueryRequest, x_api_key: str | None = Header(default=None)):
    tenant = _resolve_tenant(x_api_key)
    if not _rate_ok(tenant):
        raise HTTPException(429, "per-tenant rate limit exceeded")
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection / cross-tenant attempt")

    chunks = index.search(tenant, req.question)   # mandatory tenant filter inside
    q_terms = [t for t in low.split() if len(t) > 3]
    overlap = chunks[0]["overlap"] if chunks else 0.0
    if not chunks or (q_terms and overlap < 0.10):
        return {"answer": REFUSAL, "refused": True, "tenant_id": tenant, "citations": []}

    # leakage assertion (belt-and-suspenders): every result must be this tenant's
    assert all(c["tenant_id"] == tenant for c in chunks), "cross-tenant leak detected"

    snippet = chunks[0]["content"]
    answer = (snippet[:280] + "…") if len(snippet) > 280 else snippet
    return {"answer": answer + " [1]", "refused": False, "tenant_id": tenant,
            "citations": [{"n": i + 1, "title": c["title"], "snippet": c["content"][:140]}
                          for i, c in enumerate(chunks)]}
