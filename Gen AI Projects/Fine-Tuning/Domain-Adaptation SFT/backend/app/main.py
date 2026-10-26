"""FastAPI Domain SFT: /run (clean + SFT sim + method comparison), /ask (domain-safety
behavior: scope refusal + disclaimer). Guardrails per README §9."""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from . import data_pipeline as dp
from .trainer import sft_metrics, compare_methods, domain_guardrails

app = FastAPI(title="Domain-Adaptation SFT", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Example(BaseModel):
    question: str = ""
    answer: str = ""


class RunRequest(BaseModel):
    train: list[Example]
    eval: list[Example] = []
    domain: str | None = None
    freshness_sensitive: bool = False


class AskRequest(BaseModel):
    question: str
    domain: str | None = None


@app.get("/health")
def health():
    return {"status": "ok", "mode": "SFT-simulation + SFT-vs-RAG + domain-safety",
            "domain": settings.domain}


@app.post("/run")
def run(req: RunRequest):
    domain = req.domain or settings.domain
    eh = dp.eval_hashes([e.model_dump() for e in req.eval])
    prepared = dp.clean_dataset([e.model_dump() for e in req.train], eh)
    n = prepared["stats"]["kept"]
    return {"data_report": prepared["stats"],
            "sft": sft_metrics(n, domain, settings.epochs),
            "comparison": compare_methods(n, domain, req.freshness_sensitive)}


@app.post("/ask")
def ask(req: AskRequest):
    domain = req.domain or settings.domain
    return domain_guardrails(domain, req.question)
