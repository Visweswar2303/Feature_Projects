"""Conversational Agent with Tools — research-grade, faithful implementation.

Adds an OUTER dialogue loop on top of the tool loop: per user turn it (1) decides
answer-directly vs enter-the-tool-loop (act-vs-answer classifier), (2) resolves
follow-ups using dialogue state (pinned entities + rolling summary), and (3)
compacts history under a token budget while PINNING load-bearing facts so they
survive summarization.

Research-grade elements: a real token-budgeted context manager with pinning and
rolling summarization, an explicit act/answer decision, per-session persistent
state, and a structured trace. Multi-turn via the `session` argument.

Offline mock mode is deterministic; real with a key.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Conversational Agent with Tools"
AGENT_DESC = "Multi-turn chat with act-vs-answer routing and token-budgeted history compaction."

_llm = LLMClient()

TOOL_NAMES = ["calculator", "web_search", "web_fetch", "run_python"]
_ACT_KEYWORDS = ("weather", "price", "convert", "search", "calculate", "compute",
                 "latest", "current", "fetch", "lookup", "stock", "+", "*", "/", "sql")


@dataclass
class Session:
    sid: str
    turns: list = field(default_factory=list)      # [{role, content}]
    entities: dict = field(default_factory=dict)   # pinned, never evicted
    summary: str = ""                              # rolling summary of evicted turns


_SESSIONS: dict[str, Session] = {}


def _approx_tokens(text: str) -> int:
    return max(1, len(re.findall(r"\S+", text)))


def needs_tool(turn: str) -> bool:
    """Lightweight act-vs-answer classifier (keyword + arithmetic signal)."""
    low = turn.lower()
    if re.search(r"\d\s*[-+*/]\s*\d", turn):
        return True
    return any(k in low for k in _ACT_KEYWORDS)


def _extract_entities(turn: str) -> dict:
    """Pin simple Capitalized entities and explicit 'X is Y' facts."""
    ents = {}
    for m in re.finditer(r"\b([A-Z][a-z]{2,})\b", turn):
        ents[m.group(1)] = m.group(1)
    for m in re.finditer(r"\bmy (\w+) is ([\w@.\-]+)", turn, re.I):
        ents[m.group(1).lower()] = m.group(2)
    return ents


def compact(sess: Session, budget_tokens: int = 400, keep_recent: int = 6) -> None:
    """If history exceeds budget, summarize the oldest turns into the rolling
    summary, keep the most recent `keep_recent` verbatim, and NEVER drop pinned
    entities (they live in sess.entities, outside the evictable turns)."""
    total = sum(_approx_tokens(t["content"]) for t in sess.turns)
    if total <= budget_tokens or len(sess.turns) <= keep_recent:
        return
    old, recent = sess.turns[:-keep_recent], sess.turns[-keep_recent:]
    old_text = "\n".join(f"{t['role']}: {t['content']}" for t in old)
    res = _llm.complete(
        "Summarize this dialogue excerpt in 2 sentences, preserving names, numbers, and decisions.",
        old_text)
    sess.summary = (sess.summary + " " + res.text).strip()[:1000]
    sess.turns = recent


def _assemble_context(sess: Session, turn: str) -> str:
    parts = []
    if sess.summary:
        parts.append(f"[summary] {sess.summary}")
    if sess.entities:
        parts.append(f"[pinned facts] {sess.entities}")
    for t in sess.turns[-6:]:
        parts.append(f"{t['role']}: {t['content']}")
    parts.append(f"user: {turn}")
    return "\n".join(parts)


@dataclass
class TurnTrace:
    decision: str
    tool_calls: list = field(default_factory=list)
    answer: str | None = None
    compacted: bool = False
    llm_mode: str = "mock"


def chat(turn: str, session: str = "default", max_steps: int = 8) -> TurnTrace:
    sess = _SESSIONS.setdefault(session, Session(sid=session))
    sess.entities.update(_extract_entities(turn))
    before = len(sess.turns)
    compact(sess)
    tr = TurnTrace(decision="", llm_mode=_llm.mode, compacted=len(sess.turns) != before + 0)
    context = _assemble_context(sess, turn)

    if needs_tool(turn):
        tr.decision = "tool"
        specs, registry = T.specs_for(TOOL_NAMES), T.registry_for(TOOL_NAMES)
        from .llm import run_tool_loop
        res = run_tool_loop(_llm, "You are a helpful assistant. Use tools when needed.",
                            context, specs, registry, max_rounds=max_steps)
        tr.answer = res["answer"]
        tr.tool_calls = res["steps"]
    else:
        tr.decision = "answer-directly"
        res = _llm.complete(
            "You are a helpful conversational assistant. Use the pinned facts and summary "
            "to resolve follow-ups. Answer directly; do not call tools.", context)
        tr.answer = res.text

    sess.turns.append({"role": "user", "content": turn})
    sess.turns.append({"role": "assistant", "content": tr.answer or ""})
    return tr


def run_agent(user_input: str, max_steps: int = 8, session: str = "default") -> dict:
    tr = chat(user_input, session=session, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": [{"decision": tr.decision, "compacted": tr.compacted}] + tr.tool_calls,
        "decision": tr.decision,
        "llm_mode": tr.llm_mode,
    }
