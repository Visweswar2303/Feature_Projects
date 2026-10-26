"""Evaluation harness for the Code-Interpreter Agent (research-grade).

Runs REAL compute tasks through the agent (real subprocess execution) and checks
the printed result against ground truth.

Metrics:
  - pass_rate    : fraction of tasks whose stdout contains the gold value
  - avg_steps    : iterations to success (efficiency)
  - real_exec    : confirms execution really happened (non-empty stdout)

Run: python -m app.eval [--json]
Real execution works WITHOUT an API key (only code *writing* needs the model;
mock mode uses deterministic templates). So pass_rate is meaningful offline.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_code_agent

# (task, gold_substring)
TASKS = [
    ("Compute the 10th Fibonacci number", "55"),
    ("Sum the integers from 0 to 100", "5050"),
    ("Sort the list [5,3,8,1,9,2] ascending", "[1, 2, 3, 5, 8, 9]"),
]


def evaluate(max_steps: int = 5) -> dict:
    rows = []
    for task, gold in TASKS:
        tr = run_code_agent(task, max_steps=max_steps)
        out = (tr.answer or "")
        rows.append({
            "task": task, "gold": gold,
            "pass": gold in out,
            "steps": len(tr.steps),
            "stdout": out[:80],
            "real_exec": bool(out.strip()) and out.strip() != "no output",
        })
    n = len(rows)
    rep = {
        "llm_mode": run_code_agent("sum 0 to 10").llm_mode,
        "pass_rate": round(sum(r["pass"] for r in rows) / n, 3),
        "avg_steps": round(sum(r["steps"] for r in rows) / n, 2),
        "real_exec_all": all(r["real_exec"] for r in rows),
        "per_task": rows,
    }
    return rep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-steps", type=int, default=5)
    args = ap.parse_args()
    r = evaluate(max_steps=args.max_steps)
    if args.json:
        print(json.dumps(r, indent=2)); return
    print(f"Code-Interpreter evaluation (mode={r['llm_mode']})")
    print(f"  pass_rate     : {r['pass_rate']}")
    print(f"  avg_steps     : {r['avg_steps']}")
    print(f"  real_exec_all : {r['real_exec_all']}")
    for t in r["per_task"]:
        print(f"    [{'PASS' if t['pass'] else 'FAIL'}] {t['task']} -> {t['stdout']}")
    print("  note: code is REALLY executed in a sandbox subprocess; pass_rate holds offline "
          "via deterministic templates, and with a key the model writes the code.")


if __name__ == "__main__":
    main()
