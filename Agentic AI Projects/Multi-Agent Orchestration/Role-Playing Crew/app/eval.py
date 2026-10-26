"""Evaluation harness for the Role-Playing Crew.

Metrics:
  - deliverable_produced : final answer is non-empty
  - all_stages_ran       : researcher, analyst, writer, reviewer all appear
  - rework_bounded       : reworks <= cap
  - stage_validity       : fraction of stage outputs passing validation

Run: python -m app.eval   [--json]
Mock mode forces one rework to exercise the loop; set OPENAI_API_KEY for real review.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_crew


TASKS = [
    "Write a short brief on the benefits of caching",
    "Summarize two deployment options and recommend one",
]


def evaluate(max_rework: int = 2) -> dict:
    per_task = []
    for task in TASKS:
        tr = run_crew(task, max_rework=max_rework)
        stages = {s.stage for s in tr.stages}
        valids = [s.valid for s in tr.stages]
        per_task.append({
            "task": task,
            "deliverable_produced": bool(tr.answer and tr.answer.strip()),
            "all_stages_ran": {"researcher", "analyst", "writer", "reviewer"} <= stages,
            "rework_bounded": tr.reworks <= max_rework,
            "stage_validity": round(sum(valids) / max(1, len(valids)), 3),
            "reworks": tr.reworks,
        })
    n = len(per_task)
    return {
        "n_tasks": n,
        "llm_mode": _mode(),
        "deliverable_rate": round(sum(t["deliverable_produced"] for t in per_task) / n, 3),
        "all_stages_rate": round(sum(t["all_stages_ran"] for t in per_task) / n, 3),
        "rework_bounded_rate": round(sum(t["rework_bounded"] for t in per_task) / n, 3),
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
    print(f"Role-Playing Crew eval (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  deliverable_rate    : {rep['deliverable_rate']}")
    print(f"  all_stages_rate     : {rep['all_stages_rate']}")
    print(f"  rework_bounded_rate : {rep['rework_bounded_rate']}")
    print("  note: mock forces one rework to exercise the loop; set OPENAI_API_KEY for real review.")


if __name__ == "__main__":
    main()
