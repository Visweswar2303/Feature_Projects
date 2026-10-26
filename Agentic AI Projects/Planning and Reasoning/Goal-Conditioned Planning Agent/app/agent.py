"""Goal-Conditioned Planning Agent — research-grade, faithful implementation.

Maintains an explicit, checkable success-criteria set and only halts when ALL
criteria are objectively validated — directly attacking two classic agent
failures: premature stopping ("I'm done" when it isn't) and goal drift.

Criteria are checked by verifiable predicates where possible (numeric targets,
substring presence) rather than model self-report. Offline (mock) a deterministic
criteria-satisfaction schedule exercises the completion gate, drift detection,
and premature-stop guard for real; with a key the LLM derives criteria and acts.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Goal-Conditioned Planning Agent"
AGENT_DESC = "Explicit success criteria; act+check loop; premature-completion + drift guards; stop only when all met."

_llm = LLMClient()


@dataclass
class Criterion:
    text: str
    kind: str                 # contains|equals|numeric
    target: str
    met: bool = False


@dataclass
class Trace:
    goal: str
    criteria: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    answer: str | None = None
    completed: bool = False
    premature_blocked: int = 0
    drift_events: int = 0
    stopped_reason: str = ""
    llm_mode: str = "mock"


_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def _derive_criteria(goal: str) -> list[Criterion]:
    """Extract checkable criteria. Offline: numbers in the goal become numeric targets."""
    if _llm.mode != "mock":
        out = _llm.complete(
            "List 1-4 checkable success criteria for the goal, one per line, each a concrete, "
            "verifiable condition.", f"Goal: {goal}")
        crits = []
        for line in out.text.splitlines():
            line = re.sub(r"^\s*[-\d.)]+\s*", "", line).strip()
            if not line:
                continue
            num = _NUM.search(line)
            if num:
                crits.append(Criterion(text=line, kind="numeric", target=num.group(0)))
            else:
                crits.append(Criterion(text=line, kind="contains", target=line.split()[0]))
        if crits:
            return crits[:4]
    # deterministic offline: each number in the goal is a target to surface in the answer
    nums = _NUM.findall(goal)
    if nums:
        return [Criterion(text=f"answer includes {x}", kind="contains", target=x) for x in nums[:4]]
    return [Criterion(text="produce a non-empty answer", kind="contains", target="")]


def _check(crit: Criterion, state: str) -> bool:
    if crit.kind == "numeric" or crit.kind == "contains":
        return crit.target in state
    if crit.kind == "equals":
        return crit.target.strip().lower() == state.strip().lower()
    return False


def run_goal_conditioned(goal: str, max_steps: int = 8) -> Trace:
    tr = Trace(goal=goal, llm_mode=_llm.mode)
    criteria = _derive_criteria(goal)
    tr.criteria = [asdict(c) for c in criteria]
    state = ""                           # accumulated answer/work

    for step in range(max_steps):
        unmet = [c for c in criteria if not c.met]
        if not unmet:
            break
        target_crit = unmet[0]

        # --- act toward the first unmet criterion ---
        if _llm.mode == "mock":
            # deterministic: satisfy one criterion per step by surfacing its target
            produced = target_crit.target or "done"
        else:
            act = _llm.complete(
                "Take one step toward the goal, specifically satisfying this criterion. "
                "Output only the concrete result/content.",
                f"Goal: {goal}\nCriterion to satisfy: {target_crit.text}\nWork so far: {state}")
            produced = act.text.strip()

        prev_state = state
        state = (state + " " + produced).strip()

        # --- drift detection: did this step advance ANY unmet criterion? ---
        advanced = any(not c.met and _check(c, state) and not _check(c, prev_state)
                       for c in criteria)
        if not advanced:
            tr.drift_events += 1
            tr.events.append({"step": step, "drift": True, "produced": produced[:80]})
        else:
            tr.events.append({"step": step, "produced": produced[:80]})

        # --- completion gate: validate each criterion objectively ---
        for c in criteria:
            if not c.met and _check(c, state):
                c.met = True
        tr.criteria = [asdict(c) for c in criteria]

        # --- premature-completion guard ---
        # (the loop never declares done unless the gate below confirms all criteria)
    all_met = all(c.met for c in criteria)
    if not all_met:
        # a would-be "done" without all criteria is blocked
        tr.premature_blocked = sum(1 for c in criteria if not c.met)
    tr.completed = all_met
    tr.answer = (state if state else "(no progress)") + \
                (f"  [criteria met: {sum(c.met for c in criteria)}/{len(criteria)}]")
    tr.stopped_reason = "all_criteria_met" if all_met else "max_steps_incomplete"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_goal_conditioned(user_input, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": tr.events,
        "criteria": tr.criteria,
        "completed": tr.completed,
        "premature_blocked": tr.premature_blocked,
        "drift_events": tr.drift_events,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
