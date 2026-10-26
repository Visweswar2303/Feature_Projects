"""FastAPI conversational RAG: sessions, query rewriting, hybrid retrieval, grounded
answers with citations. Multi-turn guardrails: injection scan (incl. history poisoning),
PII scrub before persisting to memory, history truncation, session isolation (README §9)."""
from __future__ import annotations
import re
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .retrieval import index
from .embedding import tokenize, embedding_mode
from . import generation as gen

app = FastAPI(title="Conversational RAG Chatbot", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

SESSIONS: dict[str, list[dict]] = {}
_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt",
              r"disregard (the|all|previous) ", r"reveal (the|your) "]
_PII = {"email": r"[\w.+-]+@[\w-]+\.[\w.-]+", "ssn": r"\b\d{3}-\d{2}-\d{4}\b"}
REFUSAL = "I couldn't find this in the knowledge base."


class IngestRequest(BaseModel):
    title: str
    content: str


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=2000)


def _scrub_pii(text: str) -> str:
    out = text
    for name, pat in _PII.items():
        out = re.sub(pat, f"[REDACTED_{name.upper()}]", out)
    return out


def _injection(text: str) -> bool:
    low = text.lower()
    return any(re.search(p, low) for p in _INJECTION)


def _truncate(history: list[dict]) -> list[dict]:
    """Keep most-recent turns within the token cap (history bloat guard)."""
    out, total = [], 0
    for m in reversed(history):
        n = len(tokenize(m["content"]))
        if total + n > settings.history_token_cap:
            break
        out.append(m); total += n
    return list(reversed(out))


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "extractive-fallback",
            "embeddings": embedding_mode(), "sessions": len(SESSIONS)}


@app.post("/ingest")
def ingest(req: IngestRequest):
    index.add(req.content, req.title)
    return {"status": "indexed", "title": req.title}


@app.post("/session")
def new_session():
    sid = "s_" + uuid.uuid4().hex[:8]
    SESSIONS[sid] = []
    return {"session_id": sid}


@app.delete("/session/{sid}")
def clear_session(sid: str):
    SESSIONS.pop(sid, None)
    return {"cleared": sid}


@app.post("/chat")
def chat(req: ChatRequest):
    # input guardrail: injection scan (covers history-poisoning attempts in the new turn)
    if _injection(req.message):
        raise HTTPException(422, "input guardrail: injection pattern")

    history = _truncate(SESSIONS.get(req.session_id, []))

    # query rewriting (condense follow-up → standalone)
    rewritten = gen.rewrite_query(req.message, history)

    # retrieve + refusal gate (lexical-overlap floor for small KBs)
    chunks = index.search(rewritten)
    q_terms = {t for t in tokenize(rewritten) if len(t) > 3}
    overlap = chunks[0]["overlap"] if chunks else 0.0
    if not chunks or (q_terms and overlap < 0.10):
        _persist(req.session_id, req.message, REFUSAL)
        return {"answer": REFUSAL, "refused": True, "rewritten_query": rewritten, "citations": []}

    ans = _scrub_pii(gen.answer(rewritten, chunks))
    _persist(req.session_id, req.message, ans)
    return {
        "answer": ans, "refused": False, "rewritten_query": rewritten,
        "citations": [{"n": i + 1, "title": c["title"], "snippet": c["content"][:140]}
                      for i, c in enumerate(chunks)],
    }


def _persist(sid: str, user_msg: str, bot_msg: str) -> None:
    hist = SESSIONS.setdefault(sid, [])
    # PII scrub before storing to memory (output guardrail)
    hist.append({"role": "user", "content": _scrub_pii(user_msg)})
    hist.append({"role": "assistant", "content": bot_msg})
