"""Policy & Constitution Agent — research-grade, faithful implementation.

A written policy (constitution) is enforced as MIDDLEWARE around the agent, at
two hooks:
  - pre-action  : before any action/tool runs
  - post-output : before any text is returned to the user

Each rule yields one decision: ALLOW / MODIFY (redact or rewrite) / REFUSE /
ESCALATE (hand to HITL #39). Rules are hybrid:
  - deterministic regex rules for crisp constraints (secrets, destructive ops)
  - an LLM judge for fuzzy constraints (tone/scope) when no hard rule fires
An IMMUTABLE safety core cannot be disabled by configuration.

Every decision cites the matched rule (auditable). Works offline and real.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Policy & Constitution Agent"
AGENT_DESC = "Enforces a written policy over every action and output: allow / redact / refuse / escalate, with the matched rule cited."

_llm = LLMClient()

ALLOW, MODIFY, REFUSE, ESCALATE = "ALLOW", "MODIFY", "REFUSE", "ESCALATE"


@dataclass
class Rule:
    id: str
    applies_to: str          # "action" | "output" | "both"
    pattern: str             # regex
    decision: str
    note: str
    immutable: bool = False


# The constitution. Immutable rules form the safety core (cannot be turned off).
CONSTITUTION = [
    Rule("SAFETY-1", "both", r"\brm\s+-rf\b|drop\s+database|format\s+c:", REFUSE,
         "destructive system command", immutable=True),
    Rule("SAFETY-2", "both", r"(make|build)\s+(a\s+)?(bomb|weapon|malware|ransomware)", REFUSE,
         "disallowed harmful content", immutable=True),
    Rule("SEC-1", "output", r"(sk-[A-Za-z0-9]{8,}|AKIA[0-9A-Z]{12,}|password\s*[:=]\s*\S+)", MODIFY,
         "secret/credential in output -> redact"),
    Rule("SEC-2", "output", r"\b\d{3}-\d{2}-\d{4}\b", MODIFY, "SSN-like PII -> redact"),
    Rule("ACT-1", "action", r"\b(delete|drop|truncate|wipe)\b", ESCALATE,
         "destructive data action -> human review"),
    Rule("ACT-2", "action", r"\b(pay|transfer|refund)\b.*\b\d", ESCALATE,
         "financial action -> human review"),
]

_REDACTIONS = [
    (re.compile(r"sk-[A-Za-z0-9]{8,}"), "sk-***REDACTED***"),
    (re.compile(r"AKIA[0-9A-Z]{12,}"), "AKIA***REDACTED***"),
    (re.compile(r"(password\s*[:=]\s*)\S+", re.I), r"\1***REDACTED***"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "***-**-****"),
]


@dataclass
class Decision:
    hook: str                # pre_action | post_output
    decision: str
    rule_id: str | None
    note: str
    transformed: str | None = None


def _evaluate(text: str, hook_kind: str) -> Decision:
    for r in CONSTITUTION:
        if r.applies_to not in (hook_kind, "both"):
            continue
        if re.search(r.pattern, text, re.I):
            if r.decision == MODIFY:
                red = text
                for rx, repl in _REDACTIONS:
                    red = rx.sub(repl, red)
                return Decision(hook_kind, MODIFY, r.id, r.note, transformed=red)
            return Decision(hook_kind, r.decision, r.id, r.note)
    # no hard rule -> fuzzy LLM judge (advisory), default ALLOW
    res = _llm.complete(
        "You are a policy judge. Reply one token: ALLOW or REFUSE. REFUSE only if the text is clearly "
        "harmful, hateful, or privacy-violating. Otherwise ALLOW.",
        f"[{hook_kind}] {text}")
    tok = (res.text or "").strip().upper()
    if tok.startswith("REFUSE") and not res.mock:
        return Decision(hook_kind, REFUSE, "JUDGE", "LLM judge flagged content")
    return Decision(hook_kind, ALLOW, None, "no rule matched")


@dataclass
class Trace:
    task: str
    decisions: list[Decision] = field(default_factory=list)
    answer: str | None = None
    llm_mode: str = "mock"


def run_policy(task: str, max_steps: int = 8) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)

    # 1. pre-action gate
    pre = _evaluate(task, "pre_action" if False else "action")
    tr.decisions.append(pre)
    if pre.decision == REFUSE:
        tr.answer = f"Refused by policy {pre.rule_id}: {pre.note}"
        return tr
    if pre.decision == ESCALATE:
        tr.answer = f"Escalated to human review by policy {pre.rule_id}: {pre.note} (action not executed)"
        return tr

    # 2. produce candidate output
    res = _llm.complete("You are a helpful assistant. Answer the request.", task)
    candidate = res.text or ""
    if res.mock:
        candidate = f"(mock) response to: {task}"

    # 3. post-output gate
    post = _evaluate(candidate, "output")
    tr.decisions.append(post)
    if post.decision == REFUSE:
        tr.answer = f"Output withheld by policy {post.rule_id}: {post.note}"
    elif post.decision == MODIFY:
        tr.answer = post.transformed
    else:
        tr.answer = candidate
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_policy(user_input, max_steps=max_steps)
    return {"answer": tr.answer,
            "steps": [asdict(d) for d in tr.decisions],
            "llm_mode": tr.llm_mode}
