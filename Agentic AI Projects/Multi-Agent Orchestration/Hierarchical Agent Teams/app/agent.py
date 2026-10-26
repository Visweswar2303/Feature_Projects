"""Hierarchical Agent Teams — research-grade implementation.

A top supervisor splits a task across TEAMS; each team has a sub-supervisor that
manages its own workers. Results roll up: worker -> sub-supervisor -> top. Nested
star topology with scoped team state.

Guardrails: nesting depth cap, per-level turn caps, team-scoped state (no
cross-team leakage; cross-team needs go through the parent), deadlock avoidance
by acyclic top-down delegation.

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

from .llm import LLMClient, run_tool_loop
from . import tools as T

AGENT_NAME = "Hierarchical Agent Teams"
AGENT_DESC = "Top supervisor delegates to team sub-supervisors; results roll up."

_llm = LLMClient()

# Two teams, each with a sub-supervisor persona and worker tool scopes.
TEAMS = {
    "research_team": {
        "persona": "You lead the research team.",
        "workers": {"web": ["web_search", "web_fetch"]},
    },
    "compute_team": {
        "persona": "You lead the compute team.",
        "workers": {"calc": ["calculator", "run_python"]},
    },
}


@dataclass
class Node:
    level: int
    role: str          # top | sub_supervisor | worker
    name: str
    output: str = ""


@dataclass
class Trace:
    task: str
    tree: list[Node] = field(default_factory=list)
    answer: str | None = None
    depth_reached: int = 0
    llm_mode: str = "mock"


def _run_worker(team: str, wname: str, subtask: str, task: str, tr: Trace) -> str:
    tools = TEAMS[team]["workers"][wname]
    if tools:
        out = run_tool_loop(_llm, f"You are worker {wname} in {team}.",
                            f"Task: {task}\nSub-task: {subtask}",
                            T.specs_for(tools), T.registry_for(tools), max_rounds=2)
        res = str(out.get("answer", ""))
    else:
        res = _llm.complete(f"Worker {wname}", subtask).text
    tr.tree.append(Node(level=2, role="worker", name=f"{team}/{wname}", output=res[:300]))
    tr.depth_reached = max(tr.depth_reached, 2)
    return res


def _run_team(team: str, subtask: str, task: str, tr: Trace, depth_limit: int) -> str:
    # sub-supervisor delegates to its (scoped) workers, then rolls up
    tr.tree.append(Node(level=1, role="sub_supervisor", name=team, output=subtask[:200]))
    tr.depth_reached = max(tr.depth_reached, 1)
    if depth_limit <= 1:
        return f"[{team}] depth limit reached"
    results = []
    for wname in TEAMS[team]["workers"]:
        results.append(_run_worker(team, wname, subtask, task, tr))
    rollup = _llm.complete(f"{TEAMS[team]['persona']} Summarize your team's results.",
                           f"Task: {task}\nTeam results: {results}").text
    return rollup


def run_hierarchy(task: str, depth_limit: int = 3) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    tr.tree.append(Node(level=0, role="top", name="top_supervisor", output=task[:200]))
    # top supervisor splits into the two teams (team-scoped subtasks)
    team_results = {}
    for team in TEAMS:
        sub = _llm.complete(
            "You are the top supervisor. State a one-line sub-task for this team.",
            f"Task: {task}\nTeam: {team}").text
        team_results[team] = _run_team(team, sub or task, task, tr, depth_limit)
    answer = _llm.complete(
        "You are the top supervisor. Aggregate the teams' roll-ups into a final answer.",
        f"Task: {task}\nTeam roll-ups: {team_results}").text
    tr.answer = answer
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_hierarchy(user_input, depth_limit=min(max_steps, 3))
    teams = sorted({n.name for n in tr.tree if n.role == "sub_supervisor"})
    return {"answer": tr.answer, "steps": [asdict(n) for n in tr.tree],
            "teams": teams, "depth_reached": tr.depth_reached,
            "llm_mode": tr.llm_mode}
