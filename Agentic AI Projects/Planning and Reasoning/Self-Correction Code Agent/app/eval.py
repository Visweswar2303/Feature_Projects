"""Evaluation harness for the Self-Correction Code agent.

Three built-in coding tasks, each with a REAL test harness executed via the
isolated subprocess tool. Metrics:
  - pass_rate       : fraction of tasks ultimately solved (tests green)
  - avg_iterations  : mean repair iterations used
  - real_execution  : always True — code is really run

In mock mode each task uses its reference solution to exercise the real
execute->verify loop (so pass_rate reflects the harness, not model skill). With
OPENAI_API_KEY the model writes and repairs code; pass@k-iterations becomes a
real measurement of the model.

Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import run_self_correction

# (task, tests, reference_solution)
TASKS = [
    ("Write solve(n) returning the sum of 0..n.",
     "print('PASS' if solve(10)==55 else 'FAIL')\nprint('PASS' if solve(0)==0 else 'FAIL')\n",
     "def solve(n):\n    return sum(range(n+1))"),
    ("Write solve(s) returning s reversed.",
     "print('PASS' if solve('abc')=='cba' else 'FAIL')\nprint('PASS' if solve('')=='' else 'FAIL')\n",
     "def solve(s):\n    return s[::-1]"),
    ("Write solve(n) returning the nth Fibonacci (0-indexed, solve(0)=0).",
     "print('PASS' if solve(10)==55 else 'FAIL')\nprint('PASS' if solve(0)==0 else 'FAIL')\n"
     "print('PASS' if solve(1)==1 else 'FAIL')\n",
     "def solve(n):\n    a,b=0,1\n    for _ in range(n): a,b=b,a+b\n    return a"),
]


def evaluate(max_iters: int = 5) -> dict:
    per = []
    solved = 0
    iters_total = 0
    for task, tests, ref in TASKS:
        tr = run_self_correction(task, tests, reference=ref, max_iters=max_iters)
        solved += tr.solved
        iters_total += len(tr.iterations)
        per.append({"task": task, "solved": tr.solved,
                    "iterations": len(tr.iterations),
                    "stopped_reason": tr.stopped_reason, "llm_mode": tr.llm_mode})
    n = len(TASKS)
    return {
        "n_tasks": n,
        "llm_mode": per[0]["llm_mode"],
        "pass_rate": round(solved / n, 3),
        "avg_iterations": round(iters_total / n, 2),
        "real_execution": True,
        "per_task": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-iters", type=int, default=5)
    a = ap.parse_args()
    rep = evaluate(max_iters=a.max_iters)
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Self-Correction Code evaluation (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  pass_rate       : {rep['pass_rate']}  (tests executed for REAL)")
    print(f"  avg_iterations  : {rep['avg_iterations']}")
    print("  note: mock mode runs the reference solutions through the real execute->verify "
          "loop; set OPENAI_API_KEY to measure the model writing+repairing code.")


if __name__ == "__main__":
    main()
