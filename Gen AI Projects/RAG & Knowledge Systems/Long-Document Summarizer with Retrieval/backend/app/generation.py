"""Map-reduce summarization + grounded QA. Live Claude when LLM_API_KEY set, else an
extractive fallback (lead sentences per section). Self-contained."""
from __future__ import annotations
import re
import httpx

from .config import settings
from .embedding import tokenize


def _claude(system: str, user: str, max_tokens: int = 500) -> str | None:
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


def _lead(text: str, n: int = 1) -> str:
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sents[:n]).strip()


def map_summarize(section_text: str) -> str:
    out = _claude("Summarize the passage in one faithful sentence. Use only the passage.",
                  section_text, max_tokens=120)
    return out or _lead(section_text, 1)


def reduce_summarize(section_summaries: list[str]) -> str:
    joined = " ".join(section_summaries)
    out = _claude("Combine these section summaries into a coherent overall summary. "
                  "Do not add facts not present.", joined, max_tokens=400)
    return out or joined


def answer_question(question: str, context_parents: list[dict]) -> str:
    ctx = "\n\n".join(f"[{i+1}] {p['content']}" for i, p in enumerate(context_parents))
    out = _claude("Answer ONLY from the context. Cite [n]. If absent, say you couldn't find it.",
                  f"Context:\n{ctx}\n\nQuestion: {question}", max_tokens=400)
    if out:
        return out
    # extractive fallback: return best-matching parent's lead sentences
    return (_lead(context_parents[0]["content"], 2) + " [1]") if context_parents \
        else "I couldn't find this in the document."
