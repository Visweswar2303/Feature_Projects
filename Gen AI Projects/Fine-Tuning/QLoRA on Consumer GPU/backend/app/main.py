"""FastAPI QLoRA: /run cleans data then simulates 4-bit training with VRAM/quant-quality
guards. Data-safety guardrails enforced in the pipeline (README §9)."""
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import settings
from . import data_pipeline as dp
from .trainer import train


app = FastAPI(title="QLoRA on Consumer GPU", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Example(BaseModel):
    instruction: str = ""
    output: str = ""


class RunRequest(BaseModel):
    train: list[Example]
    eval: list[Example] = []
    model_params_b: float = 7.0       # billions of params (e.g. a 7B base)
    bits: int | None = None
    rank: int | None = None
    gpu_vram_gb: int | None = None
    batch_size: int | None = None


@app.get("/health")
def health():
    return {"status": "ok", "mode": "data-pipeline + QLoRA-simulation",
            "defaults": {"bits": settings.quant_bits, "rank": settings.lora_rank,
                         "gpu_vram_gb": settings.gpu_vram_gb}}


@app.post("/run")
def run(req: RunRequest):
    eh = dp.eval_hashes([e.model_dump() for e in req.eval])
    prepared = dp.clean_dataset([e.model_dump() for e in req.train], eh)
    result = train(
        n_examples=prepared["stats"]["kept"],
        model_params_b=req.model_params_b,
        bits=req.bits or settings.quant_bits,
        rank=req.rank or settings.lora_rank,
        gpu_vram_gb=req.gpu_vram_gb or settings.gpu_vram_gb,
        seq_len=settings.seq_len,
        batch=req.batch_size or settings.batch_size,
    )
    return {"data_report": prepared["stats"], "training": result}
