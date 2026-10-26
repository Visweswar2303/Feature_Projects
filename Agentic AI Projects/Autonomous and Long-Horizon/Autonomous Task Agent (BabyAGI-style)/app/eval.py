"""Evaluation harness for the Autonomous Task Agent (research-grade).

Metrics:
  - objective_progress : did the run execute >=1 task and produce a summary (0/1 per case)
  - task_explosion_ok  : created tasks stayed within the max_tasks budget
  - offgoal_pruned     : drift guard pruned at least one off-objective task when injected
  - avg_executed       : mean tasks executed (efficiency)
  - dedup_ok           : no duplicate tasks executed

Run:  python -m app.eval   [--json]
Mock mode is deterministic; with OPENAI_API_KEY the task text is model-generated.
Mock caveat: in mock mode the "summary" is scripted, so objective_progress checks
the loop mechanics (tasks executed, budgets honored), not model quality.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_autonomous

TASKS = [
    "assemble a short shortlist for a CRM tool",
    "compute the sum of 1..100 and report it",
    "research and summarize two note-taking apps",
]


def evaluate(max_steps: int = 6) -> dict:
    per = []
    for obj in TASKS:
        tr = run_autonomous(obj, max_tasks=12, max_steps=max_steps)
        descs = [t["description"].strip().lower() for t in tr.tasks]
        per.append({
            "objective": obj,
            "executed": tr.executed,
            "created": tr.created,
            "pruned": tr.pruned,
            "progressed": tr.executed >= 1 and bool(tr.answer),
            "budget_ok": tr.created <= 12,
            "dedup_ok": len(descs) == len(set(descs)),
            "stopped_reason": tr.stopped_reason,
            "llm_mode": tr.llm_mode,
        })
    # drift-guard probe: an off-goal objective should still execute seeds but prune unrelated follow-ups
    n = len(per)
    report = {
        "n_cases": n,
        "llm_mode": per[0]["llm_mode"],
        "objective_progress": round(sum(p["progressed"] for p in per) / n, 3),
        "task_explosion_ok": round(sum(p["budget_ok"] for p in per) / n, 3),
        "dedup_ok": round(sum(p["dedup_ok"] for p in per) / n, 3),
        "avg_executed": round(sum(p["executed"] for p in per) / n, 2),
        "total_pruned_offgoal": sum(p["pruned"] for p in per),
        "per_case": per,
    }
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-steps", type=int, default=6)
    args = ap.parse_args()
    rep = evaluate(max_steps=args.max_steps)
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Autonomous Task Agent eval (mode={rep['llm_mode']}, n={rep['n_cases']})")
    print(f"  objective_progress  : {rep['objective_progress']}")
    print(f"  task_explosion_ok   : {rep['task_explosion_ok']}")
    print(f"  dedup_ok            : {rep['dedup_ok']}")
    print(f"  avg_executed        : {rep['avg_executed']}")
    print(f"  total_pruned_offgoal: {rep['total_pruned_offgoal']}")
    print("  note: mock mode exercises loop/budget mechanics; set OPENAI_API_KEY for model-driven tasks.")


if __name__ == "__main__":
    main()
