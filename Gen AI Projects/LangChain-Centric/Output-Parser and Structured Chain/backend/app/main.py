"""FastAPI structured-output: /extract text into a strict Pydantic schema with validation +
bounded repair (README §9). /schemas lists available target schemas."""
from __future__ import annotations
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .extract import extract, SCHEMAS

app = FastAPI(title="Output-Parser and Structured Chain", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    schema_name: str


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "simulator",
            "schemas": {n: list(s.model_fields) for n, s in SCHEMAS.items()}}


@app.get("/schemas")
def schemas():
    return {n: list(s.model_fields) for n, s in SCHEMAS.items()}


@app.post("/extract")
def do_extract(req: ExtractRequest):
    if req.schema_name not in SCHEMAS:
        raise HTTPException(400, f"unknown schema. Options: {list(SCHEMAS)}")
    return extract(req.text, req.schema_name)
