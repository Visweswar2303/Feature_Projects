"""Evaluation harness for the Function-Calling Agent.

Metrics:
  - outcome_accuracy   : final answer contains the gold substring
  - call_validity_rate : valid tool calls / total tool calls (schema compliance)
  - call_error_rate    : tool results that were errors / total calls
  - avg_rounds         : mean tool-calling rounds (efficiency)
  - token totals

Run:  python -m app.eval   [--json]
Mock-mode outcome numbers reflect the scripted trajectory, not model skill;
set OPENAI_API_KEY for a real measurement.
"""
from __future__ import annotations

import argparse
import json
import statistics as stats

from .agent import run_function_calling

# (task, gold_substring)
TASKS = [
    ("What is 24 * 7 + 100?", "268"),
    ("Compute 2**10 using python", "1024"),
    ("What is (15 + 5) * 3?", "60"),
    ("Evaluate 100 / 4", "25"),
]


def evaluate(max_steps: int = 8) -> dict:
    per = []
    for task, gold in TASKS:
        tr = run_function_calling(task, max_steps=max_steps)
        n_calls = len(tr.calls)
        valid = sum(1 for c in tr.calls if c.valid)
        errors = sum(1 for c in tr.calls if c.error)
        per.append({
            "task": task, "answer": tr.answer,
            "outcome_ok": gold.lower() in (tr.answer or "").lower(),
            "n_calls": n_calls, "valid": valid, "errors": errors,
            "rounds": tr.rounds, "stopped": tr.stopped_reason,
        })
    n = len(per)
    total_calls = sum(p["n_calls"] for p in per) or 1
    return {
        "n_tasks": n,
        "llm_mode": run_function_calling("ping", max_steps=1).llm_mode,
        "outcome_accuracy": round(sum(p["outcome_ok"] for p in per) / n, 3),
        "call_validity_rate": round(sum(p["valid"] for p in per) / total_calls, 3),
        "call_error_rate": round(sum(p["errors"] for p in per) / total_calls, 3),
        "avg_rounds": round(stats.mean(p["rounds"] for p in per), 2),
        "per_task": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-steps", type=int, default=8)
    a = ap.parse_args()
    rep = evaluate(max_steps=a.max_steps)
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Function-Calling evaluation (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    for k in ("outcome_accuracy", "call_validity_rate", "call_error_rate", "avg_rounds"):
        print(f"  {k:20s}: {rep[k]}")
    print("  note: mock-mode outcome reflects the scripted trajectory, not model skill.")


if __name__ == "__main__":
    main()
