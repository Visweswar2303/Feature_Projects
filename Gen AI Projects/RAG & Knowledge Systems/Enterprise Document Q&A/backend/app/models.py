"""Pydantic models = the API contract from README §7."""
from __future__ import annotations
from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    document_id: str | None = None
    title: str
    content: str
    department: str = "GENERAL"
    access_level: int = 1


class IngestResponse(BaseModel):
    document_id: str
    chunks_indexed: int
    status: str = "indexed"


class QueryFilters(BaseModel):
    department: str | None = None
    access_level_max: int = 5


class QueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    filters: QueryFilters = QueryFilters()
    top_k: int | None = None


class Citation(BaseModel):
    n: int
    document_id: str
    title: str
    page: int
    section: str
    snippet: str


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    score_lexical: float
    score_dense: float
    score_fused: float
    score_rerank: float
    content: str
    department: str
    access_level: int


class QueryResponse(BaseModel):
    answer: str
    refused: bool
    citations: list[Citation] = []
    faithfulness: float = 0.0
    trace_id: str
    retrieved: list[RetrievedChunk] = []
