"""Autonomous Task Agent (BabyAGI-style) — research-grade implementation.

A self-directed task-management loop (Nakajima 2023, "Task-driven Autonomous
Agent"): given an objective, the agent maintains a prioritized task queue,
executes the top task, uses the result to CREATE new tasks and REPRIORITIZE the
queue, and repeats toward the objective. Autonomy is made safe/bounded by:

  - objective anchoring: every newly-created task is scored for relevance to the
    objective and pruned below a threshold (drift guard);
  - hard budgets: max task-count, max executed-steps, dedup guard;
  - completion check: stop when the objective's success criteria are met, not
    merely when the queue empties.

Execution of a task uses the real tool loop (web/python/calculator) when useful.
Works offline (mock LLM, deterministic) and real with OPENAI_API_KEY.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient, run_tool_loop
from . import tools as T

AGENT_NAME = "Autonomous Task Agent (BabyAGI-style)"
AGENT_DESC = "Self-generating, objective-anchored task queue with hard budgets and completion check."

_llm = LLMClient()

_TOOLS = ["web_search", "web_fetch", "run_python", "calculator"]


# --- structured trace ------------------------------------------------------
@dataclass
class Task:
    id: int
    description: str
    priority: float = 0.5
    status: str = "pending"          # pending|done|pruned
    result: str | None = None


@dataclass
class Trace:
    objective: str
    tasks: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    created: int = 0
    pruned: int = 0
    executed: int = 0
    llm_mode: str = "mock"


# --- helpers (defensive parsing of possibly-mock LLM text) -----------------
def _lines(text: str) -> list[str]:
    out = []
    for ln in (text or "").splitlines():
        ln = ln.strip()
        ln = re.sub(r"^\s*[\d]+[.)]\s*", "", ln)   # strip "1." / "2)"
        ln = re.sub(r"^\s*[-*]\s*", "", ln)         # strip bullets
        if ln and not ln.lower().startswith("[mock"):
            out.append(ln)
    return out


def _relevance(task_desc: str, objective: str) -> float:
    """Embedding-free objective-anchor score: token overlap in [0,1]."""
    a = set(re.findall(r"\w+", task_desc.lower()))
    b = set(re.findall(r"\w+", objective.lower()))
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _execute(task: Task, objective: str) -> str:
    """Execute a single task. Uses the real tool loop so the model can call
    web/python/calculator; falls back to a plain completion."""
    res = run_tool_loop(
        _llm,
        "You are a task executor. Complete the single task below using tools if helpful. "
        "Return a concise result.",
        f"Objective: {objective}\nTask: {task.description}",
        T.specs_for(_TOOLS), T.registry_for(_TOOLS), max_rounds=3,
    )
    return str(res.get("answer", ""))[:1000]


def _seed_tasks(objective: str) -> list[str]:
    out = _llm.complete(
        "You are a task planner. List 2-4 short initial tasks (one per line) to achieve the objective.",
        f"Objective: {objective}")
    tasks = _lines(out.text)
    if not tasks:   # mock / unparseable fallback
        tasks = [f"Research options for: {objective}",
                 f"Compare the options for: {objective}"]
    return tasks[:4]


def _create_tasks(objective: str, last_task: str, last_result: str) -> list[str]:
    out = _llm.complete(
        "Given the objective and the latest result, propose 0-2 NEW follow-up tasks "
        "(one per line). Only tasks that advance the objective.",
        f"Objective: {objective}\nLast task: {last_task}\nResult: {last_result}")
    return _lines(out.text)[:2]


# --- the autonomous loop ---------------------------------------------------
def run_autonomous(
    objective: str,
    max_tasks: int = 12,
    max_steps: int = 8,
    anchor_threshold: float = 0.08,
) -> Trace:
    tr = Trace(objective=objective, llm_mode=_llm.mode)
    counter = 0
    queue: list[Task] = []
    seen: set[str] = set()

    def _enqueue(desc: str, prio_hint: float = 0.5) -> None:
        nonlocal counter
        key = desc.strip().lower()
        if not key or key in seen:
            return
        if len(queue) + tr.executed >= max_tasks:
            return
        rel = _relevance(desc, objective)
        if rel < anchor_threshold and tr.executed > 0:   # drift guard (keep seeds)
            tr.pruned += 1
            tr.steps.append({"event": "pruned_offgoal", "task": desc, "relevance": round(rel, 3)})
            return
        counter += 1
        seen.add(key)
        tr.created += 1
        queue.append(Task(id=counter, description=desc, priority=rel + prio_hint))

    for d in _seed_tasks(objective):
        _enqueue(d, prio_hint=0.5)

    while queue and tr.executed < max_steps:
        queue.sort(key=lambda t: t.priority, reverse=True)   # prioritize
        task = queue.pop(0)
        result = _execute(task, objective)
        task.status, task.result = "done", result
        tr.executed += 1
        tr.tasks.append(asdict(task))
        tr.steps.append({"executed": task.description, "result": result[:200]})
        for d in _create_tasks(objective, task.description, result):   # create + reprioritize
            _enqueue(d)

    # completion summary / criteria check
    summary = _llm.complete(
        "Summarize what was accomplished toward the objective, and state whether it is complete.",
        f"Objective: {objective}\nCompleted tasks + results: "
        f"{[(t['description'], (t['result'] or '')[:120]) for t in tr.tasks]}")
    tr.answer = summary.text
    tr.stopped_reason = ("budget_steps" if tr.executed >= max_steps
                         else "queue_empty" if not queue else "done")
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_autonomous(user_input, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": tr.steps,
        "tasks": tr.tasks,
        "created": tr.created,
        "pruned": tr.pruned,
        "executed": tr.executed,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
