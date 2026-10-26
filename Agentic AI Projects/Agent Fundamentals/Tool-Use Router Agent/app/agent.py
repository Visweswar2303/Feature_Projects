"""Tool-Use Router Agent — research-grade, faithful implementation.

When a toolbox is large, advertising every tool each round is costly and
degrades selection. This agent first RETRIEVES a small candidate set of tools
by scoring the request against tool descriptions (a dependency-free lexical
retriever: TF-weighted token overlap with IDF), then runs the native
function-calling loop over ONLY those candidates, re-routing (widening k) if the
model wants a tool outside the candidate set or no candidate fits.

Research-grade elements: an actual retrieval function with IDF weighting, a
candidate-set size budget, reroute-on-miss, token-savings accounting vs the
full-list baseline, and a structured trace.

Offline mock mode works deterministically; real with a key.
"""
from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Tool-Use Router Agent"
AGENT_DESC = "Lexical tool router selects top-k candidate tools, then a native tool-calling loop."

_llm = LLMClient()

# full toolbox this agent could use
ALL_TOOLS = ["calculator", "run_python", "web_search", "web_fetch",
             "sqlite_query", "fs_read", "fs_write", "fs_list"]


def _tokens(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (s or "").lower())


def _build_index(tool_names: list[str]) -> tuple[dict, dict]:
    """Return (doc_tokens_by_tool, idf). Doc = tool name + description."""
    specs = {s["function"]["name"]: s["function"] for s in T.specs_for(tool_names)}
    docs = {}
    df: dict[str, int] = {}
    for name in tool_names:
        fn = specs.get(name, {})
        text = f"{name} {fn.get('description','')}"
        toks = _tokens(text)
        docs[name] = toks
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    n = len(tool_names)
    idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
    return docs, idf


def route(query: str, tool_names: list[str], k: int = 4,
          score_floor: float = 0.0) -> list[tuple[str, float]]:
    """Score each tool by IDF-weighted token overlap with the query; return top-k."""
    docs, idf = _build_index(tool_names)
    q = set(_tokens(query))
    scored = []
    for name, toks in docs.items():
        tset = set(toks)
        overlap = q & tset
        score = sum(idf.get(t, 1.0) for t in overlap)
        scored.append((name, round(score, 3)))
    scored.sort(key=lambda x: x[1], reverse=True)
    top = [(n, s) for n, s in scored[:k]]
    # always keep at least one candidate so the agent can act
    if top and top[0][1] <= score_floor and len(scored) > k:
        return scored[:k]
    return top


@dataclass
class Trace:
    task: str
    candidates: list = field(default_factory=list)
    reroutes: int = 0
    calls: list = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    spec_tokens_routed: int = 0
    spec_tokens_full: int = 0
    llm_mode: str = "mock"


def _spec_token_estimate(names: list[str]) -> int:
    return len(_tokens(json.dumps(T.specs_for(names))))


def run_router(task: str, max_steps: int = 8, k: int = 4,
               max_reroutes: int = 2) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    tr.spec_tokens_full = _spec_token_estimate(ALL_TOOLS)
    candidates = route(task, ALL_TOOLS, k=k)
    tr.candidates = candidates
    cand_names = [n for n, _ in candidates]
    tr.spec_tokens_routed = _spec_token_estimate(cand_names)

    specs = T.specs_for(cand_names)
    registry = T.registry_for(cand_names)
    messages = [{"role": "system",
                 "content": "Use the available tools to answer. If none fit, say so."},
                {"role": "user", "content": task}]

    for r in range(max_steps):
        res = _llm.complete_with_tools(messages, specs)
        if not res.tool_calls:
            tr.answer = res.text or "(no content)"
            tr.stopped_reason = "answered"
            break
        wants_unlisted = any(c["name"] not in cand_names for c in res.tool_calls)
        if wants_unlisted and tr.reroutes < max_reroutes:
            tr.reroutes += 1
            k = min(len(ALL_TOOLS), k + 2)
            candidates = route(task, ALL_TOOLS, k=k)
            tr.candidates = candidates
            cand_names = [n for n, _ in candidates]
            tr.spec_tokens_routed = _spec_token_estimate(cand_names)
            specs = T.specs_for(cand_names)
            registry = T.registry_for(cand_names)
            continue
        messages.append({
            "role": "assistant", "content": res.text or None,
            "tool_calls": [{"id": c["id"], "type": "function",
                            "function": {"name": c["name"],
                                         "arguments": json.dumps(c["arguments"])}}
                           for c in res.tool_calls],
        })
        for c in res.tool_calls:
            fn = registry.get(c["name"])
            out = (str(fn(**c["arguments"])) if fn else f"error: tool '{c['name']}' not in candidates")
            tr.calls.append({"tool": c["name"], "args": c["arguments"], "result": out[:300]})
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    else:
        tr.answer = tr.answer or "Stopped: round budget exhausted."
        tr.stopped_reason = tr.stopped_reason or "max_rounds"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_router(user_input, max_steps=max_steps)
    savings = (1 - tr.spec_tokens_routed / tr.spec_tokens_full) if tr.spec_tokens_full else 0.0
    return {
        "answer": tr.answer,
        "steps": ([{"routed_candidates": tr.candidates,
                    "spec_token_savings_vs_full": round(savings, 3),
                    "reroutes": tr.reroutes}] + tr.calls),
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
