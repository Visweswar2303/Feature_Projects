"""Evaluation harness for the Goal-Conditioned Planning agent.

Tasks carry explicit multi-criteria goals. Metrics:
  - completion_accuracy : fraction where the agent met all criteria AND stopped for the right reason
  - premature_stop_rate : fraction that claimed/stopped done with criteria unmet (should be ~0)
  - criteria_met_rate   : mean fraction of criteria satisfied
  - avg_drift_events

Run: python -m app.eval [--json]
Criteria are verifiable (numeric/substring), so completion is objective offline.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_goal_conditioned

# Goals whose criteria are concrete (numbers that must appear in the answer).
TASKS = [
    "Produce an answer that includes 42 and 7 and 100",
    "Deliver results containing 3 and 14 and 159",
    "Report values 8 and 16",
]
MAX_STEPS = 8


def evaluate(max_steps: int = MAX_STEPS) -> dict:
    per = []
    completed = premature = 0
    met_frac_total = drift_total = 0.0
    for task in TASKS:
        tr = run_goal_conditioned(task, max_steps=max_steps)
        n_crit = len(tr.criteria)
        n_met = sum(1 for c in tr.criteria if c["met"])
        met_frac = n_met / max(1, n_crit)
        # premature = stopped as "done" but not all criteria met (the guard should prevent this)
        is_premature = (tr.stopped_reason == "all_criteria_met") and (n_met < n_crit)
        completed += tr.completed
        premature += is_premature
        met_frac_total += met_frac
        drift_total += tr.drift_events
        per.append({"task": task, "completed": tr.completed,
                    "criteria_met": f"{n_met}/{n_crit}", "premature": is_premature,
                    "drift_events": tr.drift_events, "stopped_reason": tr.stopped_reason,
                    "llm_mode": tr.llm_mode})
    n = len(TASKS)
    return {
        "n_tasks": n,
        "llm_mode": per[0]["llm_mode"],
        "completion_accuracy": round(completed / n, 3),
        "premature_stop_rate": round(premature / n, 3),
        "criteria_met_rate": round(met_frac_total / n, 3),
        "avg_drift_events": round(drift_total / n, 2),
        "per_task": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-steps", type=int, default=MAX_STEPS)
    a = ap.parse_args()
    rep = evaluate(max_steps=a.max_steps)
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Goal-Conditioned evaluation (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  completion_accuracy : {rep['completion_accuracy']}")
    print(f"  premature_stop_rate : {rep['premature_stop_rate']}  (should be ~0)")
    print(f"  criteria_met_rate   : {rep['criteria_met_rate']}")
    print(f"  avg_drift_events    : {rep['avg_drift_events']}")
    print("  note: criteria are verifiable (substring/numeric); completion is objective offline.")


if __name__ == "__main__":
    main()
