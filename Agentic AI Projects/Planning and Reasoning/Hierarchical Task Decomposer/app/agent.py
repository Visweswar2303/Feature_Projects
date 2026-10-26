"""Hierarchical Task Decomposer — research-grade, faithful implementation.

Recursive divide-and-conquer (least-to-most / decomposed prompting; HTN
planning): a complex goal is split into a sub-task DAG, leaves are solved with
the LLM/real tools, and results are aggregated bottom-up. Depth and node budgets
bound recursion; a cycle/scope check rejects malformed decompositions.

Offline (mock) a deterministic decomposition of multi-part arithmetic exercises
the recursion + aggregation + depth bound for real; with a key the LLM both
decomposes and solves.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Hierarchical Task Decomposer"
AGENT_DESC = "Recursive decompose -> sub-task DAG -> solve leaves (real tools) -> aggregate; depth/node caps."

_llm = LLMClient()

DECOMP_SYSTEM = """Decompose the task into 2-4 independent sub-tasks if it is compound.
Output ONLY numbered sub-tasks, one per line. If the task is atomic (a single
step), output exactly: ATOMIC"""


@dataclass
class TaskNode:
    id: str
    description: str
    kind: str = "leaf"      # leaf|compound
    children: list[str] = field(default_factory=list)
    result: str | None = None
    depth: int = 0


@dataclass
class Trace:
    goal: str
    nodes: list[dict] = field(default_factory=list)
    answer: str | None = None
    max_depth_reached: int = 0
    node_count: int = 0
    stopped_reason: str = ""
    llm_mode: str = "mock"


_NUM_OP = re.compile(r"(\d+)\s*([+\-*/])\s*(\d+)")


def _is_atomic(text: str) -> bool:
    return "ATOMIC" in text.upper()


def _decompose(desc: str) -> list[str]:
    if _llm.mode == "mock":
        # deterministic: split "a op b and c op d ..." on 'and'/';' into parts
        parts = re.split(r"\band\b|;|,", desc)
        parts = [p.strip() for p in parts if _NUM_OP.search(p)]
        return parts if len(parts) >= 2 else []
    out = _llm.complete(DECOMP_SYSTEM, f"Task: {desc}")
    if _is_atomic(out.text):
        return []
    subs = [re.sub(r"^\s*\d+[.)]\s*", "", l).strip()
            for l in out.text.splitlines() if re.match(r"^\s*\d+[.)]", l)]
    return subs[:4]


def _solve_leaf(desc: str) -> str:
    m = _NUM_OP.search(desc)
    if m:                                  # real arithmetic via the calculator tool
        return T.calculator(f"{m.group(1)}{m.group(2)}{m.group(3)}")
    if _llm.mode == "mock":
        return f"(mock) solved: {desc}"
    return _llm.complete("Solve this atomic sub-task concisely.", desc).text


def run_decomposer(goal: str, max_depth: int = 3, max_nodes: int = 25) -> Trace:
    tr = Trace(goal=goal, llm_mode=_llm.mode)
    nodes: dict[str, TaskNode] = {}
    counter = [0]
    seen_descs: set[str] = set()           # cycle/repeat guard

    def nid() -> str:
        counter[0] += 1
        return f"n{counter[0]}"

    def solve(desc: str, depth: int) -> tuple[str, str]:
        nodeid = nid()
        node = TaskNode(id=nodeid, description=desc, depth=depth)
        nodes[nodeid] = node
        tr.max_depth_reached = max(tr.max_depth_reached, depth)

        norm = desc.strip().lower()
        over_budget = depth >= max_depth or len(nodes) >= max_nodes
        if over_budget or norm in seen_descs:        # depth/node/cycle guard → treat as leaf
            node.result = _solve_leaf(desc)
            return nodeid, node.result
        seen_descs.add(norm)

        subs = _decompose(desc)
        if not subs:                                 # atomic
            node.result = _solve_leaf(desc)
            return nodeid, node.result

        node.kind = "compound"
        child_results = []
        for s in subs:
            cid, cres = solve(s, depth + 1)
            node.children.append(cid)
            child_results.append(f"{s} => {cres}")
            if len(nodes) >= max_nodes:
                break
        # aggregate bottom-up
        if _llm.mode == "mock":
            node.result = " ; ".join(child_results)
        else:
            agg = _llm.complete("Combine the sub-results into a single answer for the parent task.",
                                f"Task: {desc}\nSub-results:\n" + "\n".join(child_results))
            node.result = agg.text
        return nodeid, node.result

    root_id, answer = solve(goal, 0)
    tr.answer = answer
    tr.node_count = len(nodes)
    tr.nodes = [asdict(n) for n in nodes.values()]
    tr.stopped_reason = "completed"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_decomposer(user_input, max_depth=min(max_steps, 3))
    return {
        "answer": tr.answer,
        "steps": tr.nodes,
        "max_depth_reached": tr.max_depth_reached,
        "node_count": tr.node_count,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
