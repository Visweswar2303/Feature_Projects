"""Evaluation harness for the Plan-and-Execute agent.

Metrics:
  - plan_validity_rate : fraction of generated plans that pass validate_plan (no cycles/bad deps)
  - executability      : fraction of plan steps that completed without a terminal error
  - replan_recovery    : fraction of runs that, after a failed step, still produced an answer
  - avg_plan_len, avg_steps_executed, avg_replans

Run: python -m app.eval [--json]
Reproducible fixed task set; deterministic in mock mode (note: mock drives the
real calculator, so executability is meaningful offline; plan *content* quality
needs a key).
"""
from __future__ import annotations

import argparse
import json

from .agent import run_plan_execute, _make_plan, validate_plan

TASKS = [
    "Compute 24 * 7 + 100 and report the result.",
    "Calculate (15 + 5) * 3 then subtract 20.",
    "Find 2 to the power 10 and halve it.",
    "Add 100 and 44, then divide by 12.",
]


def evaluate(max_steps: int = 8) -> dict:
    per = []
    for task in TASKS:
        plan = _make_plan(task)
        valid = validate_plan(plan) is None
        tr = run_plan_execute(task, max_steps=max_steps)
        done = sum(1 for e in tr.events if e.get("status") == "done")
        total = sum(1 for e in tr.events if "status" in e)
        per.append({
            "task": task,
            "plan_valid": valid,
            "plan_len": len(plan),
            "steps_executed": total,
            "steps_done": done,
            "executability": round(done / max(1, total), 3),
            "replans": tr.replans,
            "has_answer": bool(tr.answer and "no result" not in tr.answer.lower()),
            "llm_mode": tr.llm_mode,
        })
    n = len(per)
    return {
        "n_tasks": n,
        "llm_mode": per[0]["llm_mode"],
        "plan_validity_rate": round(sum(p["plan_valid"] for p in per) / n, 3),
        "executability": round(sum(p["executability"] for p in per) / n, 3),
        "replan_recovery": round(sum(1 for p in per if p["replans"] > 0 and p["has_answer"])
                                 / max(1, sum(1 for p in per if p["replans"] > 0)), 3)
                           if any(p["replans"] > 0 for p in per) else 1.0,
        "avg_plan_len": round(sum(p["plan_len"] for p in per) / n, 2),
        "avg_steps_executed": round(sum(p["steps_executed"] for p in per) / n, 2),
        "avg_replans": round(sum(p["replans"] for p in per) / n, 2),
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
    print(f"Plan-and-Execute evaluation (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    for k in ("plan_validity_rate", "executability", "replan_recovery",
              "avg_plan_len", "avg_steps_executed", "avg_replans"):
        print(f"  {k:20s}: {rep[k]}")
    print("  note: mock mode uses a deterministic single-step plan driving the real "
          "calculator; plan-content quality needs OPENAI_API_KEY.")


if __name__ == "__main__":
    main()
