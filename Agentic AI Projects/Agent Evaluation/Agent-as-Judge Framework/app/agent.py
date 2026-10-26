"""Agent-as-Judge Framework — research-grade.

An agent evaluates other agents' outputs against a rubric, with the well-known
judge-bias controls:
  - pointwise rubric scoring (per-criterion)
  - pairwise comparison with POSITION SWAP (judge both (A,B) and (B,A));
    inconsistent verdict -> tie (position-bias detected)
  - length-control note for verbosity bias
  - optional tool-verification of a numeric claim (grounding)

Offline (mock) uses deterministic fallbacks so the mechanics (swap, tie logic,
verification) are observable; real mode uses OpenAI for the rubric judgments.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Agent-as-Judge Framework"
AGENT_DESC = "Rubric scoring + pairwise position-swap bias control + tool-verified grounding."

_llm = LLMClient()

RUBRIC = ["accuracy", "completeness", "clarity"]


@dataclass
class PairwiseVerdict:
    winner: str                 # "a" | "b" | "tie"
    order_ab: str               # winner when shown A then B
    order_ba: str               # winner when shown B then A
    position_bias: bool         # orders disagreed
    rationale: str


def _score_pointwise(answer: str, task: str) -> dict:
    """Per-criterion 1..5. Mock fallback: length/keyword heuristic."""
    res = _llm.complete(
        "Score the answer on accuracy, completeness, clarity, each 1-5. "
        "Reply as 'accuracy=N completeness=N clarity=N'.",
        f"Task: {task}\nAnswer: {answer}")
    scores = {}
    for c in RUBRIC:
        m = re.search(rf"{c}\s*=\s*([1-5])", res.text, re.I)
        scores[c] = int(m.group(1)) if (m and not res.mock) else _heuristic(answer, c)
    scores["total"] = sum(scores[c] for c in RUBRIC)
    return scores


def _heuristic(answer: str, criterion: str) -> int:
    """Deterministic offline proxy: concise+specific scores higher; penalize padding."""
    a = answer or ""
    has_number = bool(re.search(r"\d", a))
    wordy = len(a.split()) > 40
    base = 3
    if criterion == "accuracy":
        base = 4 if has_number else 2
    elif criterion == "completeness":
        base = 4 if len(a.split()) >= 3 else 2
    elif criterion == "clarity":
        base = 2 if wordy else 4
    return max(1, min(5, base))


def _pairwise_once(task: str, first: str, second: str) -> str:
    """Return 'first' or 'second' as the winner for one ordering."""
    res = _llm.complete(
        "Compare two answers for the task. Reply exactly 'FIRST' or 'SECOND' — the better one.",
        f"Task: {task}\nFIRST: {first}\nSECOND: {second}")
    if res.mock:
        # deterministic: prefer the higher pointwise total, tie-break shorter
        sf, ss = _score_pointwise(first, task)["total"], _score_pointwise(second, task)["total"]
        if sf != ss:
            return "first" if sf > ss else "second"
        return "first" if len(first) <= len(second) else "second"
    return "first" if "FIRST" in res.text.upper() else "second"


def pairwise(task: str, a: str, b: str) -> PairwiseVerdict:
    # order 1: A first
    w1 = _pairwise_once(task, a, b)
    winner_ab = "a" if w1 == "first" else "b"
    # order 2: B first (swap)
    w2 = _pairwise_once(task, b, a)
    winner_ba = "b" if w2 == "first" else "a"
    bias = winner_ab != winner_ba
    winner = "tie" if bias else winner_ab
    return PairwiseVerdict(winner, winner_ab, winner_ba, bias,
                           "position-swapped; disagreement -> tie" if bias else "orders agreed")


def verify_numeric_claim(answer: str) -> dict | None:
    """Ground a numeric arithmetic claim like 'X op Y = Z' via the calculator tool."""
    m = re.search(r"([\d.]+\s*[-+*/]\s*[\d.]+)\s*=\s*([\d.]+)", answer)
    if not m:
        return None
    computed = T.calculator(m.group(1))
    return {"expr": m.group(1), "claimed": m.group(2), "computed": computed,
            "correct": computed.strip() == m.group(2).strip()}


# sample subjects (verbose-but-wrong vs concise-right)
A_CONCISE_RIGHT = "24*7+100 = 268."
B_VERBOSE_WRONG = ("Well, to carefully answer this, we consider the multiplication and addition in a "
                   "very thorough way across many words, and conclude the result is 270.")


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    task = "What is 24*7+100?"
    pa = _score_pointwise(A_CONCISE_RIGHT, task)
    pb = _score_pointwise(B_VERBOSE_WRONG, task)
    pw = pairwise(task, A_CONCISE_RIGHT, B_VERBOSE_WRONG)
    ver_a = verify_numeric_claim(A_CONCISE_RIGHT)
    ver_b = verify_numeric_claim(B_VERBOSE_WRONG)
    steps = [
        {"pointwise_a": pa, "pointwise_b": pb},
        {"pairwise": asdict(pw)},
        {"verify_a": ver_a, "verify_b": ver_b},
    ]
    answer = (f"Pairwise winner={pw.winner} (position_bias={pw.position_bias}). "
              f"Concise-right total={pa['total']} vs verbose-wrong total={pb['total']}. "
              f"Numeric verification: A correct={ver_a and ver_a['correct']}, "
              f"B correct={ver_b and ver_b['correct']}.")
    return {"answer": answer, "steps": steps, "llm_mode": _llm.mode}
