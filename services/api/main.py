"""FastAPI backend for the Pharma AI Intelligence Platform.

Endpoints:
  GET  /health                 — liveness
  POST /ingest                 — load seed data into ChromaDB
  POST /search                 — semantic search over the vector store
  POST /ask                    — grounded Q&A via the LangGraph agent
  GET  /drugs/{name}/interactions — explicit interaction lookup
"""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from services.agents.rag_agent import ask as agent_ask
from services.config import settings
from services.rag.vector_store import VectorStore

app = FastAPI(title="Pharma AI Intelligence Platform", version="0.1.0")

_store: VectorStore | None = None


def store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store


# ----- request models -----
class SearchRequest(BaseModel):
    query: str
    collection: str | None = None
    top_k: int | None = None


class AskRequest(BaseModel):
    question: str
    collection: str | None = None


# ----- endpoints -----
@app.get("/health")
def health() -> dict:
    return {"status": "ok", "offline_mode": settings.offline_mode}


@app.post("/ingest")
def ingest() -> dict:
    from db.seeds.pharma_seed import all_documents

    counts = store().ingest(all_documents())
    return {"ingested": counts, "total": sum(counts.values())}


@app.post("/search")
def search(req: SearchRequest) -> dict:
    results = store().search(req.query, collection=req.collection, top_k=req.top_k)
    return {"query": req.query, "count": len(results), "results": results}


@app.post("/ask")
def ask(req: AskRequest) -> dict:
    return agent_ask(req.question, collection=req.collection)


@app.get("/drugs/{name}/interactions")
def interactions(name: str) -> dict:
    from db.seeds.pharma_seed import DRUG_INTERACTIONS

    name_l = name.lower()
    hits = [i for i in DRUG_INTERACTIONS
            if name_l in i["drug_a"].lower() or name_l in i["drug_b"].lower()]
    return {"drug": name, "count": len(hits), "interactions": hits}
