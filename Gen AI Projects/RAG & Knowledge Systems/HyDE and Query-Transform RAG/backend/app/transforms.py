"""Query transforms (README §8.1): HyDE, multi-query, step-back, decompose.
Live Claude when LLM_API_KEY set; dependency-free heuristic transforms otherwise so the
bench runs offline. HyDE's hypothetical document is used ONLY as a retrieval key, never
as evidence (the leakage guardrail is enforced in main.py)."""
from __future__ import annotations
import re
import httpx

from .config import settings
from .embedding import embed, tokenize
from .retrieval import index


def _claude(system: str, user: str, max_tokens: int = 300) -> str | None:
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


# ---- passthrough ----
def passthrough(query: str):
    return {"transform": "none", "artifacts": {"query": query},
            "results": index.search_with_text(query)}


# ---- HyDE ----
def hyde(query: str):
    doc = _claude("Write a short hypothetical passage that would answer the question. "
                  "Do not hedge; write it as if it were a real document.", query, 200)
    if not doc:
        # heuristic 'hypothetical doc' = query restated as a declarative sentence
        doc = query.rstrip("?.") + ". This document explains " + query.rstrip("?.") + "."
    # retrieve using the hypothetical document's embedding
    results = index.search_with_vector(embed(doc), lexical_text=doc)
    return {"transform": "hyde", "artifacts": {"hypothetical_doc": doc}, "results": results}


# ---- multi-query ----
def multi_query(query: str):
    out = _claude(f"Generate {settings.multiquery_n} diverse paraphrases of the question, "
                  "one per line, no numbering.", query, 150)
    variants = [l.strip("- ").strip() for l in out.splitlines() if l.strip()] if out else []
    if not variants:
        variants = [query, "explain " + query.rstrip("?"), query.rstrip("?") + " details"]
    variants = variants[: settings.multiquery_n]
    # retrieve each, RRF-fuse
    fused: dict[str, dict] = {}
    for v in variants:
        for rank, r in enumerate(index.search_with_text(v)):
            e = fused.setdefault(r["id"], {**r, "rrf": 0.0})
            e["rrf"] += 1.0 / (settings.rrf_k + rank)
    results = sorted(fused.values(), key=lambda x: x["rrf"], reverse=True)[:5]
    return {"transform": "multiquery", "artifacts": {"paraphrases": variants}, "results": results}


# ---- step-back ----
def step_back(query: str):
    sb = _claude("Produce a more general 'step-back' question that provides background for "
                 "the specific question. Output only the question.", query, 80)
    if not sb:
        sb = "What are the general principles behind " + query.rstrip("?") + "?"
    results = index.search_with_text(sb + " " + query)
    return {"transform": "stepback", "artifacts": {"stepback_question": sb}, "results": results}


# ---- decompose ----
def decompose(query: str):
    out = _claude(f"Break the question into at most {settings.max_subquestions} answerable "
                  "sub-questions, one per line.", query, 200)
    subs = [l.strip("- ").strip() for l in out.splitlines() if l.strip()] if out else []
    if not subs:
        subs = re.split(r"\band\b|,", query)
        subs = [s.strip() for s in subs if len(s.strip()) > 3] or [query]
    subs = subs[: settings.max_subquestions]
    fused: dict[str, dict] = {}
    for v in subs:
        for rank, r in enumerate(index.search_with_text(v)):
            e = fused.setdefault(r["id"], {**r, "rrf": 0.0})
            e["rrf"] += 1.0 / (settings.rrf_k + rank)
    results = sorted(fused.values(), key=lambda x: x["rrf"], reverse=True)[:5]
    return {"transform": "decompose", "artifacts": {"sub_questions": subs}, "results": results}


TRANSFORMS = {"none": passthrough, "hyde": hyde, "multiquery": multi_query,
              "stepback": step_back, "decompose": decompose}
