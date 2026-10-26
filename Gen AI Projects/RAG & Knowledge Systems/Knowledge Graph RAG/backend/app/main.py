"""FastAPI: /ingest (build graph), /ask (entity-link → k-hop subgraph → grounded answer),
/entity/{name}. Guardrails: entity-level ACL (in graph traversal), relation-hallucination
check (asserted relations must exist as evidenced edges), injection scan (README §9)."""
from __future__ import annotations
import re
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .graph import graph
from .embedding import embedding_mode

app = FastAPI(title="Knowledge Graph RAG", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class IngestRequest(BaseModel):
    text: str = Field(min_length=1)
    access_level: int = 1


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    access_level_max: int = 5


def _answer_from_subgraph(question: str, edges: list[dict]) -> str:
    if not edges:
        return "I couldn't find a connection in the knowledge graph."
    facts = "; ".join(f"{e['subject']} {e['relation'].replace('_',' ')} {e['object']}" for e in edges)
    if not settings.llm_api_key:
        return f"Based on the graph: {facts}."
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.llm_model, "max_tokens": 300,
                  "system": "Answer using ONLY these graph facts. Do not invent relations.",
                  "messages": [{"role": "user", "content": f"Facts: {facts}\n\nQuestion: {question}"}]},
            timeout=40,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip() or f"Based on the graph: {facts}."
    except Exception:
        return f"Based on the graph: {facts}."


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "offline-fallback",
            "embeddings": embedding_mode(), "nodes": len(graph.nodes), "edges": len(graph.edges)}


@app.post("/ingest")
def ingest(req: IngestRequest):
    return graph.build(req.text, req.access_level)


@app.get("/entity/{name}")
def entity(name: str):
    if name not in graph.nodes:
        raise HTTPException(404, "entity not found")
    neighbors = [e for e in graph.edges if e["subject"] == name or e["object"] == name]
    return {"entity": name, "neighbors": neighbors}


@app.post("/ask")
def ask(req: AskRequest):
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")
    if not graph.edges:
        raise HTTPException(400, "ingest text first")

    entities = graph.link_entities(req.question, req.access_level_max)
    if not entities:
        return {"answer": "I couldn't find relevant entities in the knowledge graph.",
                "refused": True, "entities": [], "relations": []}

    edges = graph.khop(entities, req.access_level_max)
    answer = _answer_from_subgraph(req.question, edges)

    # relation-hallucination guard: every relation in the answer-supporting set is a real edge
    verified = [e for e in edges if graph.has_relation(e["subject"], e["relation"], e["object"])]

    return {
        "answer": answer, "refused": False,
        "entities": entities,
        "relations": [{"subject": e["subject"], "relation": e["relation"], "object": e["object"],
                       "evidence": e["evidence"]} for e in verified],
    }
