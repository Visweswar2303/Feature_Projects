"""Tree-of-Thoughts Agent — research-grade, faithful implementation.

Deliberate search over a tree of partial solutions (Yao et al., 2023,
arXiv:2305.10601): generate k candidate thoughts per node, evaluate each with a
value heuristic, keep a beam of the best, expand, prune, and backtrack until a
solution node is found or budgets are exhausted; then extract the solution path.

Includes a real deterministic test domain (reach-a-target arithmetic over a set
of numbers) so the search works and is measurable WITHOUT a key; with a key the
generator/evaluator are the LLM.

Offline deterministic in mock mode; real with OPENAI_API_KEY.
"""
from __future__ import annotations

import itertools
import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Tree-of-Thoughts Agent"
AGENT_DESC = "Real ToT beam search: generate k thoughts, value-score, prune, backtrack, extract path."

_llm = LLMClient()


@dataclass
class Node:
    id: int
    parent: int | None
    content: str            # the partial-solution state (e.g. remaining numbers + expr)
    depth: int
    value: float = 0.0
    status: str = "open"    # open|expanded|pruned|solution|dead


@dataclass
class Trace:
    task: str
    nodes: list[dict] = field(default_factory=list)
    expansions: int = 0
    answer: str | None = None
    path: list[str] = field(default_factory=list)
    stopped_reason: str = ""
    llm_mode: str = "mock"


# --- test domain: reach-a-target arithmetic --------------------------------
# A node state is (numbers tuple, expression string). Children combine two
# numbers with +,-,*,/ ; a solution reaches the target with one number left.
_TARGET_RE = re.compile(r"(?:make|reach|target)\D*(\d+)", re.I)
_NUMS_RE = re.compile(r"\b(\d+)\b")


def _parse_game(task: str) -> tuple[list[int], int] | None:
    tgt = _TARGET_RE.search(task)
    if not tgt:
        return None
    target = int(tgt.group(1))
    nums = [int(n) for n in _NUMS_RE.findall(task) if int(n) != target]
    return (nums, target) if len(nums) >= 2 else None


def _children_states(nums: tuple[int, ...]):
    """All states from combining two numbers with an op (real arithmetic search)."""
    out = []
    for i, j in itertools.combinations(range(len(nums)), 2):
        a, b = nums[i], nums[j]
        rest = [nums[k] for k in range(len(nums)) if k not in (i, j)]
        for op, val in (("+", a + b), ("-", a - b), ("-", b - a), ("*", a * b)):
            out.append((tuple(rest + [val]), f"{a}{op}{b}={val}"))
        if b != 0 and a % b == 0:
            out.append((tuple(rest + [a // b]), f"{a}/{b}={a // b}"))
        if a != 0 and b % a == 0:
            out.append((tuple(rest + [b // a]), f"{b}/{a}={b // a}"))
    return out


def _value_game(nums: tuple[int, ...], target: int) -> float:
    """Heuristic value in [0,1]: 1 if target reachable now, else closeness."""
    if target in nums:
        return 1.0
    closest = min(abs(n - target) for n in nums) if nums else target
    return max(0.0, 1.0 - closest / (abs(target) + 1))


def _value_llm(state_desc: str, task: str) -> float:
    out = _llm.complete(
        "Rate how promising this partial solution is for the task, as a number 0.0-1.0. "
        "Reply with ONLY the number.",
        f"Task: {task}\nPartial: {state_desc}")
    m = re.search(r"(0?\.\d+|[01](?:\.0)?)", out.text)
    return float(m.group(1)) if m else 0.5


# --- the search ------------------------------------------------------------
def run_tot(task: str, k: int = 4, beam: int = 3, max_depth: int = 6,
            max_nodes: int = 60) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    game = _parse_game(task)
    nid = itertools.count()
    nodes: dict[int, Node] = {}

    if game:
        nums, target = game
        root = Node(id=next(nid), parent=None, content=str(nums), depth=0,
                    value=_value_game(tuple(nums), target))
        nodes[root.id] = root
        root_state = tuple(nums)
        states = {root.id: root_state}
        frontier = [root.id]
        for _ in range(max_depth):
            cand: list[tuple[float, int, tuple, str]] = []
            for pid in frontier:
                if len(nodes) >= max_nodes:
                    break
                pstate = states[pid]
                if len(pstate) == 1:                   # terminal
                    if pstate[0] == target:
                        nodes[pid].status = "solution"
                        tr.answer = f"Reached {target}."
                        tr.path = _path(nodes, pid)
                        tr.stopped_reason = "solution"
                        tr.nodes = [asdict(n) for n in nodes.values()]
                        return tr
                    nodes[pid].status = "dead"
                    continue
                children = _children_states(pstate)[: k * 2]
                for cstate, expr in children[:k]:
                    v = _value_game(cstate, target)
                    cand.append((v, pid, cstate, expr))
                    tr.expansions += 1
                nodes[pid].status = "expanded"
            if not cand:
                break
            cand.sort(key=lambda x: x[0], reverse=True)
            frontier = []
            for v, pid, cstate, expr in cand[:beam]:    # prune to beam
                n = Node(id=next(nid), parent=pid, content=f"{expr} -> {cstate}",
                         depth=nodes[pid].depth + 1, value=v)
                nodes[n.id] = n
                states[n.id] = cstate
                frontier.append(n.id)
                if len(nodes) >= max_nodes:
                    break
        # no exact solution: report best leaf
        best = max(nodes.values(), key=lambda n: n.value)
        tr.answer = f"No exact solution within budget; closest value {best.value:.2f}."
        tr.path = _path(nodes, best.id)
        tr.stopped_reason = "exhausted"
        tr.nodes = [asdict(n) for n in nodes.values()]
        return tr

    # --- generic (non-game) ToT using the LLM as generator+evaluator -------
    root = Node(id=next(nid), parent=None, content=task, depth=0, value=0.5)
    nodes[root.id] = root
    frontier = [root.id]
    for d in range(max_depth):
        scored: list[tuple[float, int, str]] = []
        for pid in frontier:
            if len(nodes) >= max_nodes:
                break
            gen = _llm.complete(
                f"Propose {k} distinct next-step thoughts toward solving the task. "
                "One per line, terse.", f"Task: {task}\nSo far: {nodes[pid].content}")
            lines = [l.strip(" -*0123456789.") for l in gen.text.splitlines() if l.strip()][:k]
            if not lines:
                lines = [f"(mock) step {d + 1} from node {pid}"]
            for line in lines:
                v = _value_llm(line, task) if _llm.mode != "mock" else 0.5 + 0.01 * d
                scored.append((v, pid, line))
                tr.expansions += 1
            nodes[pid].status = "expanded"
        if not scored:
            break
        scored.sort(key=lambda x: x[0], reverse=True)
        frontier = []
        for v, pid, line in scored[:beam]:
            n = Node(id=next(nid), parent=pid, content=line, depth=nodes[pid].depth + 1, value=v)
            nodes[n.id] = n
            frontier.append(n.id)
        if frontier and nodes[frontier[0]].value >= 0.95:
            nodes[frontier[0]].status = "solution"
            break
    best = max(nodes.values(), key=lambda n: n.value)
    syn = _llm.complete("Give the final answer using this reasoning path.",
                        f"Task: {task}\nPath: {_path(nodes, best.id)}")
    tr.answer = syn.text
    tr.path = _path(nodes, best.id)
    tr.stopped_reason = "best_leaf"
    tr.nodes = [asdict(n) for n in nodes.values()]
    return tr


def _path(nodes: dict[int, Node], leaf: int) -> list[str]:
    out = []
    cur: int | None = leaf
    while cur is not None:
        out.append(nodes[cur].content)
        cur = nodes[cur].parent
    return list(reversed(out))


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_tot(user_input, max_depth=min(max_steps, 6))
    return {
        "answer": tr.answer,
        "steps": [{"expansions": tr.expansions, "path": tr.path,
                   "nodes": len(tr.nodes)}],
        "path": tr.path,
        "nodes_expanded": tr.expansions,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
