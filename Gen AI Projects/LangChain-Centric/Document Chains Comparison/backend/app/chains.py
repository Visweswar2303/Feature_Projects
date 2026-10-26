"""The four document-combination chains (README §4): stuff, map-reduce, refine, map-rerank.
Each returns output + stats (tokens, llm_calls). Live Claude when keyed; extractive otherwise.
A context-overflow guard routes 'stuff' to map-reduce when docs exceed the token budget."""
from __future__ import annotations
import re
import httpx

from .config import settings


def _toks(s: str) -> int:
    return len(re.findall(r"\w+", s))


def _llm(prompt: str, max_tokens: int = 200) -> str | None:
    if not settings.llm_api_key:
        return None
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages",
                       headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                                "content-type": "application/json"},
                       json={"model": settings.llm_model, "max_tokens": max_tokens,
                             "messages": [{"role": "user", "content": prompt}]},
                       timeout=40)
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", [])).strip() or None
    except Exception:
        return None


def _lead(text: str, n: int = 1) -> str:
    return " ".join(re.split(r"(?<=[.!?])\s+", text.strip())[:n]).strip()


def _summ_one(doc: str) -> tuple[str, int]:
    out = _llm(f"Summarize in one sentence:\n{doc}", 100)
    return (out or _lead(doc, 1)), (1 if out else 0)


# ---- chains ----
def stuff(docs: list[str]) -> dict:
    joined = "\n\n".join(docs)
    overflow = _toks(joined) > settings.max_context_tokens
    if overflow:
        res = map_reduce(docs)
        res["warnings"] = ["context_overflow: routed stuff -> map_reduce"]
        res["chain"] = "stuff->map_reduce"
        return res
    out = _llm(f"Summarize all of the following:\n{joined}", 250)
    calls = 1 if out else 0
    return {"chain": "stuff", "output": out or " ".join(_lead(d) for d in docs),
            "tokens": _toks(joined), "llm_calls": calls, "warnings": []}


def map_reduce(docs: list[str]) -> dict:
    mapped, calls = [], 0
    for d in docs:
        s, c = _summ_one(d); mapped.append(s); calls += c
    combined = " ".join(mapped)
    reduced = _llm(f"Combine into one summary:\n{combined}", 250)
    calls += 1 if reduced else 0
    return {"chain": "map_reduce", "output": reduced or combined,
            "tokens": sum(_toks(d) for d in docs), "llm_calls": calls, "warnings": []}


def refine(docs: list[str]) -> dict:
    summary, calls = "", 0
    for i, d in enumerate(docs):
        if i == 0:
            summary, c = _summ_one(d); calls += c
        else:
            out = _llm(f"Refine this summary:\n{summary}\n\nwith new info:\n{d}", 200)
            calls += 1 if out else 0
            summary = out or (summary + " " + _lead(d))
    return {"chain": "refine", "output": summary,
            "tokens": sum(_toks(d) for d in docs), "llm_calls": calls, "warnings": []}


def map_rerank(docs: list[str], query: str = "") -> dict:
    """Answer per doc with a confidence; pick the highest. Extractive scoring offline."""
    scored, calls = [], 0
    qterms = set(re.findall(r"\w+", query.lower()))
    for d in docs:
        overlap = len(qterms & set(re.findall(r"\w+", d.lower()))) / (len(qterms) or 1)
        scored.append((_lead(d, 1), overlap))
    scored.sort(key=lambda x: x[1], reverse=True)
    best = scored[0][0] if scored else ""
    return {"chain": "map_rerank", "output": best, "confidence": round(scored[0][1], 3) if scored else 0,
            "tokens": sum(_toks(d) for d in docs), "llm_calls": calls, "warnings": []}


CHAINS = {"stuff": stuff, "map_reduce": map_reduce, "refine": refine, "map_rerank": map_rerank}
