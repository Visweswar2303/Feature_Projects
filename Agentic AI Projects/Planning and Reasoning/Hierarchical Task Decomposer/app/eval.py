"""Evaluation harness for the Hierarchical Task Decomposer.

Multi-part arithmetic tasks whose sub-parts are really solved (via the calculator
tool) and aggregated. Metrics:
  - aggregation_correct : fraction of tasks where ALL sub-parts' real results appear in the answer
  - depth_bound_ok      : fraction of runs that respected max_depth
  - avg_nodes           : mean sub-task nodes created

Run: python -m app.eval [--json]
Runs REAL offline (arithmetic sub-tasks execute); decomposition *quality* on
open-ended tasks needs a key.
"""
from __future__ import annotations

import argparse
import json
import re

from .agent import run_decomposer

# (task, list of expected sub-results that should appear in the aggregate)
TASKS = [
    ("Compute 2+3 and 4*5 and 10-6", ["5", "20", "4"]),
    ("Compute 12/4 and 7+8", ["3", "15"]),
    ("Compute 9*9 and 100-1 and 6+6", ["81", "99", "12"]),
]
MAX_DEPTH = 3


def evaluate(max_depth: int = MAX_DEPTH) -> dict:
    per = []
    agg_ok = depth_ok = 0
    nodes_total = 0
    for task, expected in TASKS:
        tr = run_decomposer(task, max_depth=max_depth)
        ans = (tr.answer or "")
        all_present = all(e in ans for e in expected)
        within_depth = tr.max_depth_reached <= max_depth
        agg_ok += all_present
        depth_ok += within_depth
        nodes_total += tr.node_count
        per.append({"task": task, "aggregation_correct": all_present,
                    "max_depth_reached": tr.max_depth_reached,
                    "within_depth_bound": within_depth, "nodes": tr.node_count,
                    "llm_mode": tr.llm_mode})
    n = len(TASKS)
    return {
        "n_tasks": n,
        "llm_mode": per[0]["llm_mode"],
        "aggregation_correct": round(agg_ok / n, 3),
        "depth_bound_ok": round(depth_ok / n, 3),
        "avg_nodes": round(nodes_total / n, 2),
        "per_task": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-depth", type=int, default=MAX_DEPTH)
    a = ap.parse_args()
    rep = evaluate(max_depth=a.max_depth)
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Hierarchical Decomposer evaluation (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  aggregation_correct : {rep['aggregation_correct']}  (all sub-results in answer)")
    print(f"  depth_bound_ok      : {rep['depth_bound_ok']}")
    print(f"  avg_nodes           : {rep['avg_nodes']}")
    print("  note: arithmetic sub-tasks execute for REAL; open-ended decomposition needs a key.")


if __name__ == "__main__":
    main()
