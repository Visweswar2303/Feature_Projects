"""Evaluation harness for the Finite-State-Machine Agent.

Metrics (all key-independent / structural):
  - determinism       : same task run twice yields identical node sequence
  - resume_equivalence: resuming from the last checkpoint reproduces the answer
  - illegal_transition_blocked : the engine rejects an undeclared edge
  - node_sequence     : the observed path (should be plan->act->answer)

Run:  python -m app.eval  [--json]
These verify the state-machine's guarantees without needing a key.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_fsm, resume, build_graph, END

TASKS = ["What is 24 * 7 + 100?", "What is the capital of France?"]


def _determinism(task: str) -> bool:
    a = run_fsm(task)
    b = run_fsm(task)
    seq_a = [c["node"] for c in a["checkpoints"]]
    seq_b = [c["node"] for c in b["checkpoints"]]
    return seq_a == seq_b


def _resume_equiv(task: str) -> bool:
    r = run_fsm(task)
    resumed = resume(r["checkpoints"])
    return resumed.get("answer") == r["final"]["answer"]


def _illegal_blocked() -> bool:
    g = build_graph()
    # tamper: make 'act' route to a non-successor
    bad = lambda s: "answer_WRONG"
    bad.targets = ["act"]  # declared successors do NOT include the returned node
    g.add_conditional("act", bad)
    try:
        g.run({"task": "x", "scratch": [], "tool_results": [], "plan": None,
               "answer": None, "step": 0, "node": None})
        return False
    except ValueError:
        return True


def evaluate() -> dict:
    return {
        "determinism": all(_determinism(t) for t in TASKS),
        "resume_equivalence": all(_resume_equiv(t) for t in TASKS),
        "illegal_transition_blocked": _illegal_blocked(),
        "node_sequence": [c["node"] for c in run_fsm(TASKS[0])["checkpoints"]],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = evaluate()
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print("FSM agent evaluation  [structural metrics, key-independent]")
    print(f"  determinism                : {rep['determinism']}")
    print(f"  resume_equivalence         : {rep['resume_equivalence']}")
    print(f"  illegal_transition_blocked : {rep['illegal_transition_blocked']}")
    print(f"  node_sequence              : {rep['node_sequence']}")


if __name__ == "__main__":
    main()
