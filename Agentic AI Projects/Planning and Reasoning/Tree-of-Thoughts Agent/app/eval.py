"""Evaluation harness for the Tree-of-Thoughts agent.

Uses the real reach-a-target arithmetic domain (solvable by the actual search,
no LLM needed), plus a CoT-style baseline (single greedy combine) to show ToT's
search advantage.

Metrics:
  - tot_solve_rate  : fraction of puzzles ToT solves exactly
  - cot_solve_rate  : fraction a 1-shot greedy baseline solves
  - avg_nodes       : mean nodes expanded by ToT (search cost)

Run: python -m app.eval [--json]
These numbers are REAL offline (the arithmetic search executes); generic-text
ToT quality needs a key.
"""
from __future__ import annotations

import argparse
import itertools
import json

from .agent import run_tot, _children_states, _parse_game

# Solvable reach-a-target puzzles (target reachable from the numbers).
PUZZLES = [
    "Using 4 and 6, reach target 24",          # 4*6
    "Using 3, 5 and 2, reach target 30",        # 3*5*2
    "Using 10, 4 and 2, reach target 12",       # 10+4-2
    "Using 8 and 3, reach target 24",           # 8*3
    "Using 9, 3 and 1, reach target 27",        # 9*3*1
]


def _cot_baseline(task: str) -> bool:
    """One greedy combine round only (no search/backtracking)."""
    game = _parse_game(task)
    if not game:
        return False
    nums, target = game
    # greedy: take the single best first combine, then check if done or one more direct hit
    states = _children_states(tuple(nums))
    for cstate, _ in states:
        if len(cstate) == 1 and cstate[0] == target:
            return True
        if target in cstate:
            return True
    return False


def evaluate(**kw) -> dict:
    per = []
    tot_soln = cot_soln = 0
    nodes_total = 0
    for p in PUZZLES:
        tr = run_tot(p)
        solved = tr.stopped_reason == "solution"
        cot = _cot_baseline(p)
        tot_soln += solved
        cot_soln += cot
        nodes_total += tr.expansions
        per.append({"puzzle": p, "tot_solved": solved, "cot_solved": cot,
                    "nodes_expanded": tr.expansions, "llm_mode": tr.llm_mode})
    n = len(PUZZLES)
    return {
        "n_puzzles": n,
        "llm_mode": per[0]["llm_mode"],
        "tot_solve_rate": round(tot_soln / n, 3),
        "cot_solve_rate": round(cot_soln / n, 3),
        "avg_nodes": round(nodes_total / n, 1),
        "per_puzzle": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = evaluate()
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Tree-of-Thoughts evaluation (reach-a-target domain, n={rep['n_puzzles']})")
    print(f"  tot_solve_rate : {rep['tot_solve_rate']}  (beam search + backtracking)")
    print(f"  cot_solve_rate : {rep['cot_solve_rate']}  (1-shot greedy baseline)")
    print(f"  avg_nodes      : {rep['avg_nodes']}")
    print("  note: this domain runs REAL offline; ToT should match/exceed the greedy baseline.")


if __name__ == "__main__":
    main()
