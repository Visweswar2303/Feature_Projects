"""FastAPI DPO: /audit (preference-bias audit), /run (audit + DPO sim with reward-hacking
detection). Guardrails per README §9."""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from .trainer import audit_pairs, dpo_train

app = FastAPI(title="Preference Tuning (DPO)", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Pair(BaseModel):
    prompt: str = ""
    chosen: str
    rejected: str


class RunRequest(BaseModel):
    pairs: list[Pair]
    beta: float | None = None


@app.get("/health")
def health():
    return {"status": "ok", "mode": "DPO-simulation + bias-audit", "beta": settings.dpo_beta}


@app.post("/audit")
def audit(req: RunRequest):
    return audit_pairs([p.model_dump() for p in req.pairs])


@app.post("/run")
def run(req: RunRequest):
    a = audit_pairs([p.model_dump() for p in req.pairs])
    t = dpo_train(a, req.beta or settings.dpo_beta)
    return {"audit": a, "training": t}
