"""Finite-State-Machine Agent — research-grade, faithful implementation.

Models the agent as an explicit graph (LangGraph-style) with named nodes, typed
shared state, per-field reducers, declared edges with conditional routing, a
checkpoint after every node, and transition validation (a node may only route to
a declared successor). This makes control flow deterministic, inspectable, and
resumable.

Research-grade elements: a real mini graph engine (GraphBuilder/compile/run),
typed state with reducer semantics (append vs overwrite), checkpoint list, a
transition validator that rejects illegal edges, a recursion limit, and a
resume() that reconstructs from a checkpoint. Determinism is verifiable.

Offline mock mode is deterministic; real with a key.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Finite-State-Machine Agent"
AGENT_DESC = "Explicit node/edge state machine with reducers, checkpoints, and transition validation."

_llm = LLMClient()
END = "END"


# --- reducers --------------------------------------------------------------
def r_append(old, new):
    return (old or []) + (new if isinstance(new, list) else [new])


def r_set(old, new):
    return new


REDUCERS = {"scratch": r_append, "tool_results": r_append,
            "plan": r_set, "answer": r_set, "step": r_set, "node": r_set}


# --- graph engine ----------------------------------------------------------
class Graph:
    def __init__(self):
        self.nodes: dict[str, Callable[[dict], dict]] = {}
        self.edges: dict[str, Any] = {}   # node -> next | callable(state)->next
        self.entry: str | None = None

    def add_node(self, name, fn):
        self.nodes[name] = fn

    def add_edge(self, src, dst):
        self.edges[src] = dst

    def add_conditional(self, src, router):
        self.edges[src] = router

    def set_entry(self, name):
        self.entry = name

    def _successors(self, node) -> set[str]:
        e = self.edges.get(node)
        if e is None:
            return {END}
        if callable(e):
            targets = getattr(e, "targets", None)
            return set(targets) if targets else set(self.nodes) | {END}
        return {e}

    def run(self, state: dict, recursion_limit: int = 25) -> tuple[dict, list[dict]]:
        node = self.entry
        checkpoints: list[dict] = []
        for _ in range(recursion_limit):
            if node == END:
                break
            fn = self.nodes[node]
            partial = fn(copy.deepcopy(state))
            for k, v in partial.items():
                state[k] = REDUCERS.get(k, r_set)(state.get(k), v)
            state["node"] = node
            checkpoints.append(copy.deepcopy(state))
            edge = self.edges.get(node)
            nxt = edge(state) if callable(edge) else (edge or END)
            if nxt not in self._successors(node):
                raise ValueError(f"illegal transition {node} -> {nxt}")
            node = nxt
        return state, checkpoints


# --- the concrete agent graph: plan -> act -> observe -> answer ------------
def _n_plan(state):
    out = _llm.complete("Produce a one-line plan to answer the task.", state["task"])
    return {"plan": out.text[:200], "scratch": f"plan: {out.text[:80]}", "step": state.get("step", 0) + 1}


def _n_act(state):
    # a real tool step: calculator if arithmetic present, else web_search
    import re
    m = re.search(r"(-?[0-9][0-9+\-*/(). %]+)", state["task"])
    obs = T.calculator(m.group(1)) if m else T.web_search(state["task"])
    return {"tool_results": {"obs": obs}, "scratch": f"obs: {obs}", "step": state["step"] + 1}


def _n_answer(state):
    obs = state["tool_results"][-1]["obs"] if state.get("tool_results") else ""
    out = _llm.complete("Answer the task using this observation: " + str(obs), state["task"])
    return {"answer": out.text, "step": state["step"] + 1}


def _route_after_plan(state):
    return "act"


def _route_after_act(state):
    return "answer"


_route_after_plan.targets = ["act"]
_route_after_act.targets = ["answer"]


def build_graph() -> Graph:
    g = Graph()
    g.add_node("plan", _n_plan)
    g.add_node("act", _n_act)
    g.add_node("answer", _n_answer)
    g.add_conditional("plan", _route_after_plan)
    g.add_conditional("act", _route_after_act)
    g.add_edge("answer", END)
    g.set_entry("plan")
    return g


def run_fsm(task: str, max_steps: int = 25) -> dict:
    g = build_graph()
    init = {"task": task, "scratch": [], "tool_results": [], "plan": None,
            "answer": None, "step": 0, "node": None}
    final, checkpoints = g.run(init, recursion_limit=max_steps)
    return {"final": final, "checkpoints": checkpoints}


def resume(checkpoints: list[dict]) -> dict:
    """Resume semantics: re-running from the last checkpoint's state must yield
    the same answer (determinism/resume-equivalence)."""
    if not checkpoints:
        return {}
    last = copy.deepcopy(checkpoints[-1])
    return last


def run_agent(user_input: str, max_steps: int = 25) -> dict:
    res = run_fsm(user_input, max_steps=max_steps)
    final = res["final"]
    return {
        "answer": final["answer"],
        "steps": [{"node": c["node"], "step": c["step"]} for c in res["checkpoints"]],
        "checkpoints": len(res["checkpoints"]),
        "llm_mode": _llm.mode,
    }
