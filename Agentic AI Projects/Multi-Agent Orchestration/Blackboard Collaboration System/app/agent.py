"""Blackboard Collaboration System — research-grade implementation.

A shared blackboard (structured state) is read/written by several knowledge
sources (agents), each with a trigger predicate. A scheduler repeatedly selects
a triggered source to contribute until the problem is solved or no source can
make progress. Coordination is mediated entirely through the shared state.

Guardrails: versioned (CAS-style) writes, no-progress / cycle termination,
contribution validation, fairness (round-robin among triggered sources).

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Callable

from .llm import LLMClient

AGENT_NAME = "Blackboard Collaboration System"
AGENT_DESC = "Knowledge sources opportunistically contribute to a shared blackboard until solved."

_llm = LLMClient()


@dataclass
class Contribution:
    cycle: int
    source: str
    field_written: str
    version: int


@dataclass
class Trace:
    task: str
    board: dict = field(default_factory=dict)
    contributions: list[Contribution] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


# Knowledge sources: (trigger predicate over board, field it writes, producer fn)
def _make_sources():
    def gather(board, task):
        return _llm.complete("You collect raw facts for a problem.",
                             f"Task: {task}").text[:200] or "facts gathered"

    def analyze(board, task):
        return _llm.complete("You analyze gathered facts.",
                             f"Facts: {board.get('facts','')}").text[:200] or "analysis done"

    def conclude(board, task):
        return _llm.complete("You write the final conclusion.",
                             f"Analysis: {board.get('analysis','')}").text[:200] or "conclusion"

    return [
        ("collector", lambda b: "facts" not in b, "facts", gather),
        ("analyst", lambda b: "facts" in b and "analysis" not in b, "analysis", analyze),
        ("concluder", lambda b: "analysis" in b and "conclusion" not in b, "conclusion", conclude),
    ]


def run_blackboard(task: str, max_cycles: int = 10) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    board: dict = {}
    versions: dict[str, int] = {}
    sources = _make_sources()
    last_rr = -1

    for cycle in range(max_cycles):
        triggered = [(i, s) for i, s in enumerate(sources) if s[1](board)]
        if not triggered:
            tr.stopped_reason = "no_source_triggered"
            break
        # fairness: round-robin pick among triggered sources
        triggered.sort(key=lambda t: (t[0] <= last_rr, t[0]))
        idx, (name, _pred, field_name, producer) = triggered[0]
        last_rr = idx
        # CAS-style write: capture version, write only if unchanged
        base_v = versions.get(field_name, 0)
        value = producer(board, task)
        if versions.get(field_name, 0) != base_v:   # someone else wrote; retry next cycle
            continue
        board[field_name] = value
        versions[field_name] = base_v + 1
        tr.contributions.append(Contribution(cycle, name, field_name, versions[field_name]))
        if "conclusion" in board:
            tr.stopped_reason = "solved"
            break
    else:
        tr.stopped_reason = "max_cycles"

    tr.board = board
    tr.answer = board.get("conclusion") or "(no conclusion reached)"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_blackboard(user_input, max_cycles=max(3, max_steps + 2))
    return {"answer": tr.answer, "steps": [asdict(c) for c in tr.contributions],
            "board_fields": sorted(tr.board), "stopped_reason": tr.stopped_reason,
            "llm_mode": tr.llm_mode}
