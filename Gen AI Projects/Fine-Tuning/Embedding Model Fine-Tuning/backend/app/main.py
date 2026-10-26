"""FastAPI embedding fine-tuning: /mine (hard negatives + false-negative flags), /loss
(InfoNCE), /evaluate (retrieval metrics), /leakage-check. Guardrails per README §9."""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from .embedding import embedding_mode
from . import training as T

app = FastAPI(title="Embedding Model Fine-Tuning", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class MineRequest(BaseModel):
    query: str
    positive: str
    corpus: list[str]


class LossRequest(BaseModel):
    query: str
    positive: str
    negatives: list[str]


class QA(BaseModel):
    query: str
    positive: str


class EvalRequest(BaseModel):
    queries: list[QA]
    corpus: list[str]


class LeakageRequest(BaseModel):
    train: list[QA]
    test: list[QA]


@app.get("/health")
def health():
    return {"status": "ok", "embeddings": embedding_mode(),
            "neg_topk": settings.neg_topk, "temperature": settings.temperature}


@app.post("/mine")
def mine(req: MineRequest):
    negs = T.mine_hard_negatives(req.query, req.positive, req.corpus)
    return {"hard_negatives": negs,
            "false_negatives_flagged": sum(1 for n in negs if n["false_negative"])}


@app.post("/loss")
def loss(req: LossRequest):
    return {"infonce_loss": T.infonce_loss(req.query, req.positive, req.negatives)}


@app.post("/evaluate")
def evaluate(req: EvalRequest):
    return T.evaluate_retrieval([q.model_dump() for q in req.queries], req.corpus)


@app.post("/leakage-check")
def leakage(req: LeakageRequest):
    n = T.leakage_check([q.model_dump() for q in req.train], [q.model_dump() for q in req.test])
    return {"leaked_test_positives": n, "clean": n == 0}
