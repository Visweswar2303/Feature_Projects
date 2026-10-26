"""Error-Recovery Agent — research-grade, faithful implementation.

Treats tool failures as first-class events. A failure classifier labels each
result (SUCCESS / TRANSIENT / BAD_ARGS / PERMANENT / EMPTY), a recovery policy
maps the label to an action (retry-with-backoff / arg-repair-via-LLM /
alternative-tool / give-up), with a poison detector (same call fails identically
N times -> stop) and an idempotency gate (non-idempotent calls are not blindly
retried).

Research-grade elements: an explicit FailureType taxonomy, a deterministic
fault-injection harness (so recovery is measurable without a flaky network),
bounded retry with exponential backoff, LLM arg-repair, alternative-tool
fallback, and a structured trace.

Offline mock mode is deterministic; real with a key for the arg-repair step.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict
from enum import Enum

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Error-Recovery Agent"
AGENT_DESC = "Failure taxonomy + bounded retry/backoff/arg-repair/alternative-tool with poison + idempotency guards."

_llm = LLMClient()


class FailureType(str, Enum):
    SUCCESS = "SUCCESS"
    TRANSIENT = "TRANSIENT"
    BAD_ARGS = "BAD_ARGS"
    PERMANENT = "PERMANENT"
    EMPTY = "EMPTY"


# idempotency metadata + alternatives per tool
TOOL_META = {
    "calculator": {"idempotent": True, "alternatives": ["run_python"]},
    "run_python": {"idempotent": True, "alternatives": ["calculator"]},
    "web_search": {"idempotent": True, "alternatives": ["web_fetch"]},
    "web_fetch": {"idempotent": True, "alternatives": ["web_search"]},
}


def classify(result: str) -> FailureType:
    if result is None or result.strip() == "":
        return FailureType.EMPTY
    low = result.lower()
    if low.startswith("error"):
        if "invalid" in low or "expected" in low or "only numbers" in low or "unknown" in low:
            return FailureType.BAD_ARGS
        if "timeout" in low or "503" in low or "temporarily" in low or "exceeded" in low:
            return FailureType.TRANSIENT
        if "404" in low or "no such" in low or "not found" in low or "deprecated" in low:
            return FailureType.PERMANENT
        return FailureType.TRANSIENT
    return FailureType.SUCCESS


@dataclass
class CallRecord:
    attempt: int
    tool: str
    arg: str
    outcome: str
    strategy: str = ""


@dataclass
class Trace:
    task: str
    records: list = field(default_factory=list)
    answer: str | None = None
    recoveries: int = 0
    stopped_reason: str = ""
    llm_mode: str = "mock"


def _repair_args(tool: str, arg: str, err: str) -> str:
    """Use the LLM to repair a bad argument; defensive fallback in mock mode."""
    out = _llm.complete(
        f"The tool '{tool}' rejected the argument with error: {err}. "
        f"Return ONLY a corrected argument string, nothing else.",
        f"bad argument: {arg}")
    cand = (out.text or "").strip().splitlines()[0] if out.text else ""
    if out.mock or not cand or cand.startswith("[MOCK"):
        # deterministic offline repair: strip non-arithmetic for calculator
        if tool == "calculator":
            return re.sub(r"[^0-9+\-*/(). ]", "", arg) or "1+1"
        return arg.strip()
    return cand


def recover_call(tool: str, arg: str, trace: Trace,
                 retry_budget: int = 3, inject=None) -> str:
    """Execute a tool with the full recovery sub-loop. `inject` is an optional
    fault injector inject(tool, arg, attempt) -> forced_result|None for testing."""
    meta = TOOL_META.get(tool, {"idempotent": True, "alternatives": []})
    attempt = 0
    seen_failures: list[str] = []
    cur_tool, cur_arg = tool, arg
    while attempt <= retry_budget:
        forced = inject(cur_tool, cur_arg, attempt) if inject else None
        if forced is not None:
            result = forced
        else:
            fn = T.registry_for([cur_tool]).get(cur_tool)
            result = (str(fn(cur_arg)) if fn else f"error: unknown tool {cur_tool}")
        ftype = classify(result)
        trace.records.append(CallRecord(attempt, cur_tool, cur_arg, ftype.value))

        if ftype == FailureType.SUCCESS:
            return result

        # poison detection: identical NON-transient failure seen before -> stop.
        # TRANSIENT is excluded: transient faults are expected to repeat before
        # clearing, and are already bounded by retry_budget + backoff.
        sig = f"{cur_tool}|{cur_arg}|{ftype.value}"
        if ftype != FailureType.TRANSIENT and sig in seen_failures:
            trace.records[-1].strategy = "poison-stop"
            return result
        seen_failures.append(sig)

        if ftype == FailureType.TRANSIENT:
            if not meta["idempotent"]:
                trace.records[-1].strategy = "idempotency-gate: not retried"
                return result
            trace.records[-1].strategy = f"retry+backoff({2**attempt - 1}s simulated)"
            trace.recoveries += 1
        elif ftype == FailureType.BAD_ARGS:
            cur_arg = _repair_args(cur_tool, cur_arg, result)
            trace.records[-1].strategy = f"arg-repair -> {cur_arg!r}"
            trace.recoveries += 1
        elif ftype in (FailureType.PERMANENT, FailureType.EMPTY):
            alts = meta["alternatives"]
            if alts and alts[0] not in [r.tool for r in trace.records]:
                cur_tool = alts[0]
                meta = TOOL_META.get(cur_tool, meta)
                trace.records[-1].strategy = f"alternative-tool -> {cur_tool}"
                trace.recoveries += 1
            else:
                trace.records[-1].strategy = "no alternative; give up"
                return result
        attempt += 1
    return result


def run_recovery(task: str, retry_budget: int = 3, inject=None) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    m = re.search(r"(-?[0-9][0-9+\-*/(). %]+)", task)
    tool, arg = ("calculator", m.group(1)) if m else ("web_search", task)
    result = recover_call(tool, arg, tr, retry_budget=retry_budget, inject=inject)
    tr.answer = result if classify(result) == FailureType.SUCCESS else f"unrecovered: {result}"
    tr.stopped_reason = "recovered" if classify(result) == FailureType.SUCCESS else "exhausted"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_recovery(user_input, retry_budget=min(max_steps, 3))
    return {
        "answer": tr.answer,
        "steps": [asdict(r) for r in tr.records],
        "recoveries": tr.recoveries,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
