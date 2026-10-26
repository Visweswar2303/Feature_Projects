"""Supervisor-Worker multi-agent system — research-grade implementation.

A central supervisor decomposes a task and routes each sub-task to a specialist
worker agent (researcher / coder / writer), collects results, and synthesizes a
final answer. Star topology: workers never talk directly; all control flows
through the supervisor.

Guardrails: bounded supervisor turns, routing-loop / ping-pong detection,
worker role-scoping (each worker only gets its own tools), result aggregation.

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient, run_tool_loop
from . import tools as T

AGENT_NAME = "Supervisor-Worker System"
AGENT_DESC = "A supervisor routes sub-tasks to specialist workers and aggregates results."

_llm = LLMClient()

# Worker roster: name -> (persona, tool subset). Role-scoping is enforced by only
# ever handing a worker its own tools.
WORKERS = {
    "researcher": ("You are a research specialist. Gather facts needed for the sub-task.",
                   ["web_search", "web_fetch"]),
    "coder": ("You are a coding specialist. Write and run code to solve the sub-task.",
              ["run_python", "calculator"]),
    "writer": ("You are a writing specialist. Synthesize prose from provided material.",
               []),
}


@dataclass
class RouteStep:
    turn: int
    sub_task: str = ""
    worker: str = ""
    result: str = ""
    note: str = ""


@dataclass
class Trace:
    task: str
    steps: list[RouteStep] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


def _route(task: str, results: list[str], turn: int) -> tuple[str, str]:
    """Supervisor picks the next (worker, sub_task) or signals finish.

    Returns ("FINISH", "") to stop. Deterministic in mock mode: researcher then
    coder then finish."""
    roster = ", ".join(WORKERS)
    res = _llm.complete(
        f"You are a supervisor. Workers: {roster}. Given the task and results so far, "
        f"reply with either 'ROUTE <worker>: <sub-task>' or 'FINISH' when done.",
        f"Task: {task}\nResults so far: {results}")
    text = res.text or ""
    if not res.mock:
        m = re.match(r"\s*ROUTE\s+(\w+)\s*:\s*(.+)", text, re.I | re.S)
        if m and m.group(1).lower() in WORKERS:
            return m.group(1).lower(), m.group(2).strip()
        return "FINISH", ""
    # deterministic mock routing plan
    plan = [("researcher", f"research: {task}"), ("coder", f"compute/verify: {task}")]
    if turn < len(plan):
        return plan[turn]
    return "FINISH", ""


def _run_worker(worker: str, sub_task: str, task: str) -> str:
    persona, tool_names = WORKERS[worker]
    if tool_names:  # role-scoped tools only
        out = run_tool_loop(_llm, persona,
                            f"Overall task: {task}\nYour sub-task: {sub_task}",
                            T.specs_for(tool_names), T.registry_for(tool_names),
                            max_rounds=3)
        return str(out.get("answer", ""))
    return _llm.complete(persona, f"Overall task: {task}\nYour sub-task: {sub_task}").text


def run_supervisor(task: str, max_turns: int = 6) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    results: list[str] = []
    recent_routes: list[tuple[str, str]] = []
    for turn in range(max_turns):
        worker, sub_task = _route(task, results, turn)
        if worker == "FINISH":
            tr.stopped_reason = "supervisor_finish"
            break
        # routing-loop / ping-pong guard: same (worker, sub_task) repeated
        recent_routes.append((worker, sub_task))
        if recent_routes.count((worker, sub_task)) > 2:
            tr.steps.append(RouteStep(turn=turn, worker=worker, sub_task=sub_task,
                                      note="routing-loop guard: repeated route; forcing finish"))
            tr.stopped_reason = "routing_loop_guard"
            break
        result = _run_worker(worker, sub_task, task)
        results.append(f"[{worker}] {result}")
        tr.steps.append(RouteStep(turn=turn, worker=worker, sub_task=sub_task,
                                  result=result[:400]))
    else:
        tr.stopped_reason = "max_turns"
    # aggregation
    agg = _llm.complete("You are the supervisor. Synthesize a final answer from the "
                        "worker results. Use only what workers reported.",
                        f"Task: {task}\nWorker results: {results}")
    tr.answer = agg.text
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_supervisor(user_input, max_turns=max_steps)
    return {"answer": tr.answer, "steps": [asdict(s) for s in tr.steps],
            "stopped_reason": tr.stopped_reason, "workers_used": sorted(
                {s.worker for s in tr.steps if s.worker}),
            "llm_mode": tr.llm_mode}
