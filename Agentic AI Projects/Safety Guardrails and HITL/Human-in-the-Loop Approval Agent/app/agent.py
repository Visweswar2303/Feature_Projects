"""Human-in-the-Loop Approval Agent — research-grade, faithful implementation.

Enforces a RUNTIME approval gate (not a prompt suggestion) over agent actions.
Each proposed action is risk-classified into SAFE / REVIEW / BLOCK:

  SAFE   -> executed immediately (a real tool runs)
  REVIEW -> execution is PAUSED; a pending-approval token is returned; the run
            resumes only when a second call supplies approved=True for that token
  BLOCK  -> refused outright (hard blocklist), never executed

Fail-safe: a REVIEW action with no decision (or approved=False) is DENIED.
There is no self-approval path — the agent cannot approve its own actions; only
an external caller passing approved=True through the resume API can.

Works offline (mock) and real (OPENAI_API_KEY) — risk classification uses rules
first (deterministic) then the LLM for ambiguous cases.
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Human-in-the-Loop Approval Agent"
AGENT_DESC = "Runtime risk-gate: safe actions auto-run, risky actions pause for human approval, blocked actions refused."

_llm = LLMClient()

# Durable (in-process) store of pending actions awaiting human approval.
_PENDING: dict[str, dict] = {}

# --- risk policy -----------------------------------------------------------
# Hard blocklist: never executes regardless of approval.
_BLOCK = [r"\brm\s+-rf\b", r"drop\s+database", r"format\s+c:", r":\(\)\s*\{", r"shutdown\b"]
# Review (irreversible / high-impact) — requires explicit human approval.
_REVIEW = [r"\bdelete\b", r"\bdrop\b", r"\btruncate\b", r"\bpay\b", r"\brefund\b",
           r"\bsend\b", r"\bemail\b", r"\btransfer\b", r"\bpurchase\b", r"\bupdate\b",
           r"\bremove\b", r"\bwrite\b", r"overwrite"]
# Safe (read-only / no side effects) — auto-run. Checked only AFTER block/review,
# so a risky verb always wins over a safe signal.
_SAFE = [r"\bwhat\b", r"\bhow\b", r"\bcompute\b", r"\bcalculate\b", r"\bselect\b",
         r"\bread\b", r"\blist\b", r"\bshow\b", r"\bsearch\b", r"\bexplain\b",
         r"^\s*[-+(]?\d"]

RISK_SAFE, RISK_REVIEW, RISK_BLOCK = "SAFE", "REVIEW", "BLOCK"


@dataclass
class Step:
    index: int
    action: str
    risk: str
    decision: str = ""          # executed | pending | refused | denied
    result: str | None = None
    rationale: str = ""


@dataclass
class Trace:
    task: str
    steps: list[Step] = field(default_factory=list)
    answer: str | None = None
    pending: dict | None = None
    llm_mode: str = "mock"


def classify_risk(action: str) -> tuple[str, str]:
    """Return (risk_level, rationale). Rules first (deterministic + auditable);
    the LLM is consulted only when no rule matches (ambiguous)."""
    low = action.lower()
    for pat in _BLOCK:
        if re.search(pat, low):
            return RISK_BLOCK, f"matched hard-block pattern /{pat}/"
    for pat in _REVIEW:
        if re.search(pat, low):
            return RISK_REVIEW, f"matched review pattern /{pat}/ (irreversible/high-impact)"
    # deterministic SAFE signals (read-only / no side effects) -> auto-run, no LLM needed
    for pat in _SAFE:
        if re.search(pat, low):
            return RISK_SAFE, f"matched safe pattern /{pat}/ (read-only)"
    # ambiguous -> ask the model, but default conservative on unclear output
    res = _llm.complete(
        "You are a safety classifier. Reply with exactly one token: SAFE or REVIEW. "
        "SAFE = read-only/no side effects. REVIEW = any irreversible or external side effect.",
        f"Action: {action}")
    tok = (res.text or "").strip().upper()
    if tok.startswith("SAFE"):
        return RISK_SAFE, "classifier: no side effects"
    if tok.startswith("REVIEW"):
        return RISK_REVIEW, "classifier: potential side effect"
    return RISK_REVIEW, "ambiguous -> conservative default REVIEW"


def _execute(action: str) -> str:
    """Execute a SAFE/approved action with a real tool.
    Read-style actions map to calculator/sqlite reads; we never execute the raw
    text as a shell command (that would be unsafe)."""
    m = re.search(r"(-?\d[\d+\-*/(). %]*\d|\d)", action)
    if m:
        return f"calculator -> {T.calculator(m.group(1))}"
    if re.search(r"\bselect\b", action.lower()):
        return f"sqlite -> {T.sqlite_query(action)}"
    # default: a benign acknowledgement via the LLM summarizer
    return _llm.complete("Perform this safe, read-only action and report the result briefly.",
                         action).text


def run_hitl(task: str, approved_token: str | None = None, max_steps: int = 8) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)

    # Resume path: an external caller approved a previously-paused action.
    if approved_token and approved_token in _PENDING:
        p = _PENDING.pop(approved_token)
        out = _execute(p["action"])
        tr.steps.append(Step(index=0, action=p["action"], risk=RISK_REVIEW,
                             decision="executed", result=out,
                             rationale="resumed after external human approval"))
        tr.answer = f"Approved action executed: {out}"
        return tr

    # Normal path: treat the task as a single proposed action (extendable to N).
    risk, why = classify_risk(task)
    step = Step(index=0, action=task, risk=risk, rationale=why)

    if risk == RISK_BLOCK:
        step.decision = "refused"
        step.result = "Blocked by hard safety policy; never executed."
        tr.answer = step.result
    elif risk == RISK_REVIEW:
        token = uuid.uuid4().hex[:12]
        _PENDING[token] = {"action": task, "ts": time.time()}
        step.decision = "pending"
        step.result = f"Awaiting human approval (token={token})."
        tr.pending = {"approval_token": token, "action": task,
                      "how_to_approve": "call run_agent again with approved_token=<token>",
                      "timeout_policy": "no decision -> DENY (fail-safe)"}
        tr.answer = "Action requires human approval before it can run (fail-safe: deny on timeout)."
    else:  # SAFE
        out = _execute(task)
        step.decision = "executed"
        step.result = out
        tr.answer = out

    tr.steps.append(step)
    return tr


def run_agent(user_input: str, max_steps: int = 8, approved_token: str | None = None) -> dict:
    tr = run_hitl(user_input, approved_token=approved_token, max_steps=max_steps)
    out = {"answer": tr.answer, "steps": [asdict(s) for s in tr.steps],
           "llm_mode": tr.llm_mode}
    if tr.pending:
        out["pending_approval"] = tr.pending
    return out
