"""Evaluation harness for the ReAct agent (research-grade).

Metrics (trajectory + outcome):
  - outcome_accuracy : fraction of tasks whose final answer contains the gold answer
  - tool_accuracy    : fraction of tasks where the expected tool was used at least once
  - avg_steps        : mean number of steps (efficiency)
  - parse_fail_rate  : fraction of steps with a parse error
  - avg_latency_ms / token totals

Run:
    python -m app.eval            # from the project root
Reproducible: fixed task set + deterministic mock mode (no key) or real mode
(OPENAI_API_KEY set). Use --json for machine-readable output.

This is a reference-free + reference-based harness: outcome uses gold strings;
trajectory metrics use the structured Trace. Extend TASKS with your own cases.
"""
from __future__ import annotations

import argparse
import json
import statistics as stats

from .agent import run_react

# (task, gold_substring, expected_tool)
TASKS = [
    ("What is 24 * 7 + 100?", "268", "calculator"),
    ("Compute (15 + 5) * 3", "60", "calculator"),
    ("What is 2 to the power 10? Use python.", "1024", "run_python"),
    ("What is 100 divided by 4?", "25", "calculator"),
]


def evaluate(max_steps: int = 8) -> dict:
    per_task = []
    for task, gold, exp_tool in TASKS:
        tr = run_react(task, max_steps=max_steps)
        tools_used = {s.action for s in tr.steps if s.action}
        n_parse_err = sum(1 for s in tr.steps if s.parse_error)
        per_task.append({
            "task": task,
            "answer": tr.answer,
            "outcome_ok": gold.lower() in (tr.answer or "").lower(),
            "tool_ok": exp_tool in tools_used,
            "steps": len(tr.steps),
            "parse_errors": n_parse_err,
            "latency_ms": sum(s.latency_ms for s in tr.steps),
            "stopped_reason": tr.stopped_reason,
            "llm_mode": tr.llm_mode,
        })
    n = len(per_task)
    total_steps = sum(t["steps"] for t in per_task)
    report = {
        "n_tasks": n,
        "llm_mode": per_task[0]["llm_mode"] if per_task else "mock",
        "outcome_accuracy": round(sum(t["outcome_ok"] for t in per_task) / n, 3),
        "tool_accuracy": round(sum(t["tool_ok"] for t in per_task) / n, 3),
        "avg_steps": round(total_steps / n, 2),
        "parse_fail_rate": round(sum(t["parse_errors"] for t in per_task) / max(1, total_steps), 3),
        "avg_latency_ms": round(stats.mean(t["latency_ms"] for t in per_task), 1),
        "per_task": per_task,
    }
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-steps", type=int, default=8)
    args = ap.parse_args()
    rep = evaluate(max_steps=args.max_steps)
    if args.json:
        print(json.dumps(rep, indent=2))
        return
    print(f"ReAct evaluation  (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  outcome_accuracy : {rep['outcome_accuracy']}")
    print(f"  tool_accuracy    : {rep['tool_accuracy']}")
    print(f"  avg_steps        : {rep['avg_steps']}")
    print(f"  parse_fail_rate  : {rep['parse_fail_rate']}")
    print(f"  avg_latency_ms   : {rep['avg_latency_ms']}")
    print("  note: in mock mode outcome_accuracy reflects the scripted trajectory, "
          "not model skill; set OPENAI_API_KEY for a real measurement.")


if __name__ == "__main__":
    main()
