"""Evaluation harness for the Reflexion agent.

Core claim under test: success improves with trial number as verbal reflections
accumulate. Metrics:
  - success_at_trial[k] : fraction of tasks solved by trial k (cumulative)
  - avg_trials_to_solve : mean trials for solved tasks
  - final_success_rate

Run: python -m app.eval [--json]
Mock mode uses a deterministic improving signal (score rises with #reflections)
to demonstrate the monotone success-vs-trial curve; with a key the gains come
from the model's actual reflections. Tasks here carry gold answers so the
evaluator is verifiable (exact match), not model self-judgment.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_reflexion

# (task, gold) — verifiable evaluation
TASKS = [
    ("State the capital of France.", "Paris"),
    ("What is 12 * 12?", "144"),
    ("Name the largest planet in the solar system.", "Jupiter"),
    ("What is the chemical symbol for gold?", "Au"),
]
MAX_TRIALS = 4


def evaluate(max_trials: int = MAX_TRIALS) -> dict:
    solved_by_trial = [0] * (max_trials + 1)
    trials_to_solve = []
    final_solved = 0
    per = []
    for task, gold in TASKS:
        tr = run_reflexion(task, gold=gold, max_trials=max_trials)
        solved_trial = None
        for t in tr.trials:
            if t["score"] >= 1.0:
                solved_trial = t["n"] + 1
                break
        if solved_trial:
            for k in range(solved_trial, max_trials + 1):
                solved_by_trial[k] += 1
            trials_to_solve.append(solved_trial)
            final_solved += 1
        per.append({"task": task, "solved_at_trial": solved_trial,
                    "best_score": tr.best_score, "n_reflections": len(tr.reflections),
                    "llm_mode": tr.llm_mode})
    n = len(TASKS)
    return {
        "n_tasks": n,
        "llm_mode": per[0]["llm_mode"],
        "success_at_trial": {k: round(solved_by_trial[k] / n, 3) for k in range(1, max_trials + 1)},
        "final_success_rate": round(final_solved / n, 3),
        "avg_trials_to_solve": round(sum(trials_to_solve) / len(trials_to_solve), 2)
                               if trials_to_solve else None,
        "per_task": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-trials", type=int, default=MAX_TRIALS)
    a = ap.parse_args()
    rep = evaluate(max_trials=a.max_trials)
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Reflexion evaluation (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  success@trial   : {rep['success_at_trial']}")
    print(f"  final_success   : {rep['final_success_rate']}")
    print(f"  avg_trials      : {rep['avg_trials_to_solve']}")
    print("  note: success should be non-decreasing in trial number as reflections accumulate.")


if __name__ == "__main__":
    main()
