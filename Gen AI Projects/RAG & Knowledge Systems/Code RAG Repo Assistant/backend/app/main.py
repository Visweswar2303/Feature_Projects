"""FastAPI Code RAG: /ingest (AST index a file), /ask (hybrid retrieval + grounded answer),
/symbol/{name} (definitions + callers). Guardrails: secret redaction in retrieved +
generated code, injection scan, refusal when symbol not found (README §9)."""
from __future__ import annotations
import re
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .indexer import index
from .embedding import embedding_mode

app = FastAPI(title="Code RAG Repo Assistant", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]
# secret patterns: common API-key / token / password shapes
_SECRETS = [
    (r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[\w\-/.+=]{8,}['\"]?", "credential"),
    (r"AKIA[0-9A-Z]{16}", "aws_key"),
    (r"sk-[A-Za-z0-9]{20,}", "api_key"),
    (r"ghp_[A-Za-z0-9]{20,}", "github_token"),
]


class IngestRequest(BaseModel):
    path: str
    source: str = Field(min_length=1)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def _redact_secrets(code: str) -> tuple[str, int]:
    if settings.secret_scan != "on":
        return code, 0
    out, n = code, 0
    for pat, label in _SECRETS:
        out, c = re.subn(pat, f"[REDACTED_{label.upper()}]", out)
        n += c
    return out, n


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "offline-fallback",
            "embeddings": embedding_mode(), "symbols": len(index.symbols)}


@app.post("/ingest")
def ingest(req: IngestRequest):
    return index.add_file(req.path, req.source)


@app.get("/symbol/{name}")
def symbol(name: str):
    defs = index.definition(name)
    if not defs:
        raise HTTPException(404, f"symbol '{name}' not found")
    return {
        "name": name,
        "definitions": [{"path": s.path, "line_start": s.line_start, "line_end": s.line_end,
                         "kind": s.kind} for s in defs],
        "callers": index.callers(name),
    }


@app.post("/ask")
def ask(req: AskRequest):
    low = req.question.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")
    if not index.symbols:
        raise HTTPException(400, "ingest code first")

    hits = index.search(req.question)
    if not hits or hits[0]["score_dense"] < 0.1:
        return {"answer": "I couldn't find relevant code.", "refused": True, "citations": []}

    # secret redaction on retrieved code (output guardrail)
    total_redactions = 0
    for h in hits:
        h["code"], c = _redact_secrets(h["code"])
        total_redactions += c

    top = hits[0]
    if settings.llm_api_key:
        answer = _llm_answer(req.question, hits) or _extractive(top)
        answer, c = _redact_secrets(answer)   # redact generated code too
        total_redactions += c
    else:
        answer = _extractive(top)

    return {
        "answer": answer, "refused": False, "secrets_redacted": total_redactions,
        "citations": [{"n": i + 1, "symbol": h["symbol"], "path": h["path"],
                       "line_start": h["line_start"], "line_end": h["line_end"],
                       "snippet": h["code"][:200]} for i, h in enumerate(hits)],
    }


def _extractive(top: dict) -> str:
    where = f"`{top['symbol']}` ({top['kind']}) is defined in {top['path']}:" \
            f"{top['line_start']}-{top['line_end']}."
    doc = f" {top['docstring']}" if top["docstring"] else ""
    return where + doc + " [1]"


def _llm_answer(question: str, hits: list[dict]) -> str | None:
    ctx = "\n\n".join(f"[{i+1}] {h['path']}:{h['line_start']} ({h['symbol']})\n{h['code']}"
                      for i, h in enumerate(hits))
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.llm_model, "max_tokens": 400,
                  "system": "Answer about the code using ONLY the provided snippets. Cite path:line [n].",
                  "messages": [{"role": "user", "content": f"Code:\n{ctx}\n\nQuestion: {question}"}]},
            timeout=40,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip() or None
    except Exception:
        return None
