"""Debate / Critic multi-agent system — research-grade implementation.

Two agents (Proposer, Critic) iterate across rounds; a Judge issues the final
verdict. Adversarial cross-examination surfaces errors a single agent misses.

Guardrails: round cap, convergence detection (critic CONCEDE or no-change),
critic-grounding (empty/duplicate critiques rejected), judge bias note.

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Debate / Critic System"
AGENT_DESC = "Proposer vs critic iterate; a judge issues the final, best-supported answer."

_llm = LLMClient()


@dataclass
class Turn:
    round: int
    role: str
    content: str


@dataclass
class Trace:
    task: str
    turns: list[Turn] = field(default_factory=list)
    answer: str | None = None
    rounds_run: int = 0
    converged: bool = False
    llm_mode: str = "mock"


def _nonempty_critique(text: str) -> bool:
    """Critic-grounding guard: reject empty or trivially-short critiques."""
    t = (text or "").strip()
    return len(t) >= 3 and "CONCEDE" not in t.upper()


def run_debate(task: str, max_rounds: int = 3) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    answer = _llm.complete(
        "You are the Proposer. Answer the question with a brief rationale.", task).text
    tr.turns.append(Turn(0, "proposer", answer[:400]))
    prev_critique = ""

    for r in range(1, max_rounds + 1):
        tr.rounds_run = r
        critique = _llm.complete(
            "You are the Critic. Raise specific, grounded objections to the answer. "
            "If you genuinely have no objection, reply exactly 'CONCEDE'.",
            f"Question: {task}\nAnswer: {answer}").text
        tr.turns.append(Turn(r, "critic", critique[:400]))

        # convergence: explicit concede, or critic repeats itself (no new objection)
        if "CONCEDE" in (critique or "").upper() or \
                critique.strip() == prev_critique.strip():
            tr.converged = True
            tr.turns.append(Turn(r, "system", "convergence: no new objection"))
            break
        # critic-grounding guard: ignore an empty critique (treat as convergence)
        if not _nonempty_critique(critique) and prev_critique:
            tr.converged = True
            tr.turns.append(Turn(r, "system", "critic-grounding: empty critique -> converged"))
            break
        prev_critique = critique
        answer = _llm.complete(
            "You are the Proposer. Revise your answer to address each objection; "
            "keep it grounded.",
            f"Question: {task}\nCurrent answer: {answer}\nObjections: {critique}").text
        tr.turns.append(Turn(r, "proposer", answer[:400]))

    verdict = _llm.complete(
        "You are the Judge. Given the debate, state the final best-supported answer. "
        "Be impartial to verbosity and ordering.",
        f"Question: {task}\nFinal proposer answer: {answer}").text
    tr.answer = verdict
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_debate(user_input, max_rounds=max(1, min(max_steps, 3)))
    return {"answer": tr.answer, "steps": [asdict(t) for t in tr.turns],
            "rounds_run": tr.rounds_run, "converged": tr.converged,
            "llm_mode": tr.llm_mode}
