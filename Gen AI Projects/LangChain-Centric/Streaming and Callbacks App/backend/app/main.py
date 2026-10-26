"""FastAPI streaming app: GET /stream (SSE) with rate-limit, token/cost caps, and
content-safety cut mid-stream. GET /usage summary (README §9)."""
from __future__ import annotations
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .config import settings
from .streaming import stream_response, rate_ok

app = FastAPI(title="Streaming and Callbacks App", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-stream" if settings.llm_api_key else "canned-stream",
            "max_tokens": settings.max_tokens, "cost_cap_usd": settings.cost_cap_usd}


@app.get("/stream")
def stream(message: str, request: Request):
    client = request.client.host if request.client else "anon"
    if not rate_ok(client):
        raise HTTPException(429, "rate limit exceeded")
    if not message.strip():
        raise HTTPException(400, "empty message")
    return StreamingResponse(stream_response(message), media_type="text/event-stream")
