"""Answer generation. Uses the Anthropic API if LLM_API_KEY is set, otherwise falls
back to a fully-offline extractive answer built from the top re-ranked chunks so the
whole pipeline (and its guardrails) runs with zero configuration."""
from __future__ import annotations
import httpx

from .config import settings


def _extractive_answer(question: str, chunks: list[dict]) -> str:
    """Offline fallback: stitch the most relevant sentences with citation markers."""
    if not chunks:
        return "I couldn't find this in the knowledge base."
    parts = []
    for i, c in enumerate(chunks[:3], start=1):
        snippet = c["content"].strip()
        if len(snippet) > 300:
            snippet = snippet[:300].rsplit(" ", 1)[0] + "…"
        parts.append(f"{snippet} [{i}]")
    return " ".join(parts)


def generate(question: str, chunks: list[dict]) -> str:
    if not chunks:
        return "I couldn't find this in the knowledge base."
    if not settings.llm_api_key:
        return _extractive_answer(question, chunks)

    context = "\n\n".join(
        f"[{i}] (source: {c['title']} p.{c['page']})\n{c['content']}"
        for i, c in enumerate(chunks, start=1)
    )
    system = (
        "You answer ONLY from the provided context. Cite every claim with [n]. "
        "If the context does not contain the answer, say you couldn't find it. "
        "Never use outside knowledge."
    )
    try:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.llm_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": settings.llm_model,
                "max_tokens": 600,
                "system": system,
                "messages": [{"role": "user",
                              "content": f"Context:\n{context}\n\nQuestion: {question}"}],
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return "".join(b.get("text", "") for b in data.get("content", [])).strip() \
            or _extractive_answer(question, chunks)
    except Exception:
        # Degraded mode (README §9.5): fall back to extractive answer, never crash.
        return _extractive_answer(question, chunks)
