"""Evaluation harness for Hierarchical Agent Teams.

Metrics:
  - both_teams_engaged : both sub-supervisors contributed
  - depth_bound_ok     : depth never exceeds the configured limit
  - rollup_ok          : top produced a non-empty aggregated answer
  - workers_reached    : at least one worker per team ran

Run: python -m app.eval   [--json]
Mock mode is deterministic; set OPENAI_API_KEY for real delegation.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_hierarchy, TEAMS


TASKS = [
    "Research a topic and compute a related number",
    "Gather facts and verify an arithmetic claim",
]


def evaluate(depth_limit: int = 3) -> dict:
    per_task = []
    for task in TASKS:
        tr = run_hierarchy(task, depth_limit=depth_limit)
        subs = {n.name for n in tr.tree if n.role == "sub_supervisor"}
        workers = [n for n in tr.tree if n.role == "worker"]
        per_task.append({
            "task": task,
            "both_teams_engaged": subs >= set(TEAMS),
            "depth_bound_ok": tr.depth_reached <= depth_limit,
            "rollup_ok": bool(tr.answer and tr.answer.strip()),
            "workers_reached": len(workers) >= len(TEAMS),
            "depth_reached": tr.depth_reached,
        })
    n = len(per_task)
    return {
        "n_tasks": n,
        "llm_mode": _mode(),
        "both_teams_rate": round(sum(t["both_teams_engaged"] for t in per_task) / n, 3),
        "depth_bound_rate": round(sum(t["depth_bound_ok"] for t in per_task) / n, 3),
        "rollup_rate": round(sum(t["rollup_ok"] for t in per_task) / n, 3),
        "per_task": per_task,
    }


def _mode() -> str:
    from .llm import LLMClient
    return LLMClient().mode


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Hierarchical Teams eval (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  both_teams_rate : {rep['both_teams_rate']}")
    print(f"  depth_bound_rate: {rep['depth_bound_rate']}")
    print(f"  rollup_rate     : {rep['rollup_rate']}")
    print("  note: mock delegation is deterministic; set OPENAI_API_KEY for real.")


if __name__ == "__main__":
    main()
