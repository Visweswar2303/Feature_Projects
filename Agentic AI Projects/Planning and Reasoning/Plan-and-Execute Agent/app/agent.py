"""Plan-and-Execute Agent — research-grade, faithful implementation.

Separates planning from execution (Wang et al., 2023, "Plan-and-Solve";
LLMCompiler; BabyAGI lineage): a planner emits a dependency-ordered plan, an
executor runs each step with real tools, and a replanner revises the *remaining
tail* when a step fails — preserving completed work.

Not a sketch: includes plan parsing into a step DAG, cycle/validity checking,
per-step tool execution via run_tool_loop, failure detection, bounded
replanning, and a structured trace for evaluation (see eval.py).

Offline deterministic in mock mode; real with OPENAI_API_KEY.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient, run_tool_loop
from . import tools as T

AGENT_NAME = "Plan-and-Execute Agent"
AGENT_DESC = "Planner -> executor -> replanner loop with real tools, plan validation, and budgets."

_llm = LLMClient()

TOOL_NAMES = ["calculator", "web_search", "web_fetch", "run_python"]

PLANNER_SYSTEM = """You are a task planner. Produce a concise ordered plan.
Output ONLY numbered steps, one per line, each an imperative action. Max 5 steps.
If a step depends on earlier results, phrase it to use them.
Do not solve the task; only plan it."""


@dataclass
class PlanStep:
    id: int
    description: str
    depends_on: list[int] = field(default_factory=list)
    status: str = "pending"          # pending|done|failed
    result: str | None = None
    tool_steps: list = field(default_factory=list)


@dataclass
class Trace:
    task: str
    plan: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    answer: str | None = None
    replans: int = 0
    stopped_reason: str = ""
    llm_mode: str = "mock"


# --- plan parsing + validation --------------------------------------------
_RE_STEP = re.compile(r"^\s*(\d+)[.)]\s*(.+?)\s*$")
_RE_DEP = re.compile(r"\b(?:step|from)\s*#?(\d+)", re.I)


def parse_plan(text: str, task: str) -> list[PlanStep]:
    steps: list[PlanStep] = []
    for line in text.splitlines():
        m = _RE_STEP.match(line)
        if not m:
            continue
        sid = int(m.group(1))
        desc = m.group(2).strip()
        deps = [int(d) for d in _RE_DEP.findall(desc) if int(d) < sid]
        steps.append(PlanStep(id=sid, description=desc, depends_on=deps))
    if not steps:                       # mock / unparseable → single-step plan
        steps = [PlanStep(id=1, description=f"Accomplish: {task}")]
    return steps[:5]


def validate_plan(steps: list[PlanStep]) -> str | None:
    """Return an error string if the plan is invalid (cycle / bad dep), else None."""
    ids = {s.id for s in steps}
    for s in steps:
        for d in s.depends_on:
            if d not in ids:
                return f"step {s.id} depends on missing step {d}"
            if d >= s.id:
                return f"step {s.id} has forward/self dependency on {d} (cycle risk)"
    return None


def _make_plan(goal: str) -> list[PlanStep]:
    out = _llm.complete(PLANNER_SYSTEM, f"Task: {goal}")
    return parse_plan(out.text, goal)


# --- the loop --------------------------------------------------------------
def run_plan_execute(task: str, max_steps: int = 8, max_replans: int = 2) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    specs, registry = T.specs_for(TOOL_NAMES), T.registry_for(TOOL_NAMES)

    plan = _make_plan(task)
    err = validate_plan(plan)
    if err:
        tr.events.append({"plan_invalid": err})
        plan = [PlanStep(id=1, description=f"Accomplish: {task}")]   # safe fallback
    tr.plan = [asdict(s) for s in plan]

    results: list[str] = []
    executed = 0
    i = 0
    while i < len(plan) and executed < max_steps:
        step = plan[i]
        ctx = (f"Overall task: {task}\nCurrent step: {step.description}\n"
               f"Prior results: {results[-2:] if results else 'none'}")
        if _llm.mode == "mock":
            # deterministic: run the one obviously-useful real tool
            expr = re.sub(r"[^0-9+\-*/(). ]", "", task).strip()
            res_ans = T.calculator(expr) if expr else f"(mock) did: {step.description}"
            res = {"answer": res_ans, "steps": [{"tool": "calculator", "args": {"expression": expr}, "result": res_ans}] if expr else []}
        else:
            res = run_tool_loop(_llm, "Execute this single step and report its result.",
                                ctx, specs, registry, max_rounds=3)
        ans = str(res.get("answer", ""))
        failed = ("error" in ans.lower()) and not res.get("steps")
        step.status = "failed" if failed else "done"
        step.result = ans
        step.tool_steps = res.get("steps", [])
        results.append(ans)
        tr.events.append({"executed_step": step.id, "desc": step.description,
                          "status": step.status, "result": ans[:160]})
        executed += 1

        if failed and tr.replans < max_replans and executed < max_steps:
            tail = _make_plan(f"{task} (step failed: {step.description}; results: {results})")
            # renumber tail after current step, keep completed prefix
            base = step.id
            for k, s in enumerate(tail, start=1):
                s.id = base + k
                s.depends_on = []
            plan = plan[: i + 1] + tail
            tr.replans += 1
            tr.events.append({"replan_tail": [s.description for s in tail]})
        i += 1

    final = _llm.complete("Summarize the outcome for the user using the step results.",
                          f"Task: {task}\nResults: {results}")
    tr.answer = final.text if _llm.mode != "mock" else (results[-1] if results else "(no result)")
    tr.stopped_reason = "completed" if i >= len(plan) else "max_steps"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_plan_execute(user_input, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": [{"plan": tr.plan}] + tr.events,
        "replans": tr.replans,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
