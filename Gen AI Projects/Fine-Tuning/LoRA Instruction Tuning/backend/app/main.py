"""FastAPI LoRA tuning: /prepare (clean + safety report), /train (run tuning job over cleaned
data), /run (prepare+train in one). Guardrails are enforced in the data pipeline (README §9)."""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from . import data_pipeline as dp
from .trainer import train

app = FastAPI(title="LoRA Instruction Tuning", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Example(BaseModel):
    instruction: str = ""
    output: str = ""


class PrepareRequest(BaseModel):
    train: list[Example]
    eval: list[Example] = []


class RunRequest(PrepareRequest):
    rank: int | None = None
    alpha: int | None = None
    epochs: int | None = None


@app.get("/health")
def health():
    return {"status": "ok", "mode": "data-pipeline + training-simulation",
            "defaults": {"rank": settings.lora_rank, "alpha": settings.lora_alpha,
                         "epochs": settings.epochs}}


@app.post("/prepare")
def prepare(req: PrepareRequest):
    eh = dp.eval_hashes([e.model_dump() for e in req.eval])
    return dp.clean_dataset([e.model_dump() for e in req.train], eh)


@app.post("/run")
def run(req: RunRequest):
    eh = dp.eval_hashes([e.model_dump() for e in req.eval])
    prepared = dp.clean_dataset([e.model_dump() for e in req.train], eh)
    result = train(
        n_examples=prepared["stats"]["kept"],
        rank=req.rank or settings.lora_rank,
        alpha=req.alpha or settings.lora_alpha,
        epochs=req.epochs or settings.epochs,
        lr=settings.learning_rate,
    )
    return {"data_report": prepared["stats"], "training": result}
