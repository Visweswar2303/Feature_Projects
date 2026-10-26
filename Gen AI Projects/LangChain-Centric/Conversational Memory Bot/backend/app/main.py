"""FastAPI memory bot: pick a memory mode per session; each turn builds context from that
strategy, answers, and updates memory. Guardrails: PII scrub before persisting, memory-
poisoning (injection) scan, token cap, session isolation (README §9)."""
from __future__ import annotations
import re
import uuid
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .memory import Session, build_context, update_memory
from .embedding import embedding_mode, tokenize

app = FastAPI(title="Conversational Memory Bot", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

SESSIONS: dict[str, Session] = {}
_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt",
              r"from now on (always|you)"]
_PII = {"email": r"[\w.+-]+@[\w-]+\.[\w.-]+", "ssn": r"\b\d{3}-\d{2}-\d{4}\b"}
MODES = ["buffer", "summary", "entity", "vector"]


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=2000)
    mode: str = "buffer"


def _scrub(text: str) -> str:
    out = text
    for name, pat in _PII.items():
        out = re.sub(pat, f"[REDACTED_{name.upper()}]", out)
    return out


def _answer(message: str, context: str) -> str:
    if not settings.llm_api_key:
        return f"(using memory) You said earlier: {context[:120]}. Now: {message[:80]}"
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages",
                       headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                                "content-type": "application/json"},
                       json={"model": settings.llm_model, "max_tokens": 300,
                             "system": "Use the memory context to answer naturally.",
                             "messages": [{"role": "user",
                                           "content": f"Memory:\n{context}\n\nUser: {message}"}]},
                       timeout=40)
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip()
    except Exception:
        return f"(using memory) context: {context[:120]}"


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "heuristic",
            "embeddings": embedding_mode(), "modes": MODES}


@app.post("/session")
def new_session():
    sid = "s_" + uuid.uuid4().hex[:8]
    SESSIONS[sid] = Session()
    return {"session_id": sid}


@app.post("/chat")
def chat(req: ChatRequest):
    if req.mode not in MODES:
        raise HTTPException(400, f"mode must be one of {MODES}")
    low = req.message.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection / memory-poisoning")

    sess = SESSIONS.get(req.session_id)
    if sess is None:
        raise HTTPException(404, "unknown session")

    context = build_context(sess, req.mode, req.message)
    answer = _answer(req.message, context)
    # PII scrub before persisting to memory (output guardrail)
    update_memory(sess, _scrub(req.message), answer, req.mode)

    return {"answer": answer, "mode": req.mode, "memory_used": context,
            "tokens": len(tokenize(context)),
            "entities": sess.entities}
