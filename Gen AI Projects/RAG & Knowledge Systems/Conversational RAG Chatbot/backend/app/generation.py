"""Query rewriting (condense follow-up → standalone) and grounded answer generation.
Live Claude when LLM_API_KEY set; rule-based rewrite + extractive answer otherwise."""
from __future__ import annotations
import re
import httpx

from .config import settings


def _claude(system: str, user: str, max_tokens: int = 400) -> str | None:
    if not settings.llm_api_key:
        return None
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.llm_model, "max_tokens": max_tokens,
                  "system": system, "messages": [{"role": "user", "content": user}]},
            timeout=40,
        )
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip() or None
    except Exception:
        return None


_FOLLOWUP = re.compile(r"\b(it|that|those|these|the (second|first|other) one|and (for|about)|what about)\b", re.I)


def rewrite_query(question: str, history: list[dict]) -> str:
    """Condense a context-dependent follow-up into a standalone query."""
    if not history or not _FOLLOWUP.search(question):
        return question
    hist = "\n".join(f"{m['role']}: {m['content']}" for m in history[-4:])
    out = _claude(
        "Rewrite the user's follow-up as a standalone search query using the conversation. "
        "Output ONLY the rewritten query.",
        f"Conversation:\n{hist}\n\nFollow-up: {question}",
        max_tokens=80,
    )
    if out:
        return out.strip().strip('"')
    # heuristic fallback: append the last user topic noun-ish phrase
    last_user = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    return f"{question} ({last_user})" if last_user else question


def answer(question: str, chunks: list[dict]) -> str:
    if not chunks:
        return "I couldn't find this in the knowledge base."
    ctx = "\n\n".join(f"[{i+1}] {c['content']}" for i, c in enumerate(chunks))
    out = _claude("Answer ONLY from context. Cite [n]. If absent, say you couldn't find it.",
                  f"Context:\n{ctx}\n\nQuestion: {question}")
    if out:
        return out
    snippet = chunks[0]["content"].strip()
    if len(snippet) > 280:
        snippet = snippet[:280].rsplit(" ", 1)[0] + "…"
    return f"{snippet} [1]"
