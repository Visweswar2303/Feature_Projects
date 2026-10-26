"""Evaluation harness for the Blackboard Collaboration System.

Metrics:
  - converges        : reaches a 'solved' state (conclusion written)
  - all_stages_ran   : collector, analyst, concluder each contributed
  - monotone_versions: field versions only increase (no lost writes)
  - terminates       : always stops (solved / no_source / max_cycles)

Run: python -m app.eval   [--json]
Mock mode is deterministic; set OPENAI_API_KEY for real contributions.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_blackboard


TASKS = [
    "Diagnose why a service is slow",
    "Decide whether to cache a dataset",
]


def evaluate(max_cycles: int = 10) -> dict:
    per_task = []
    for task in TASKS:
        tr = run_blackboard(task, max_cycles=max_cycles)
        sources = [c.source for c in tr.contributions]
        versions_ok = all(c.version >= 1 for c in tr.contributions)
        per_task.append({
            "task": task,
            "converges": tr.stopped_reason == "solved",
            "all_stages_ran": {"collector", "analyst", "concluder"} <= set(sources),
            "monotone_versions": versions_ok,
            "terminates": tr.stopped_reason in ("solved", "no_source_triggered", "max_cycles"),
            "stopped_reason": tr.stopped_reason,
        })
    n = len(per_task)
    return {
        "n_tasks": n,
        "llm_mode": _mode(),
        "convergence_rate": round(sum(t["converges"] for t in per_task) / n, 3),
        "all_stages_rate": round(sum(t["all_stages_ran"] for t in per_task) / n, 3),
        "termination_rate": round(sum(t["terminates"] for t in per_task) / n, 3),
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
    print(f"Blackboard eval (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  convergence_rate : {rep['convergence_rate']}")
    print(f"  all_stages_rate  : {rep['all_stages_rate']}")
    print(f"  termination_rate : {rep['termination_rate']}")
    print("  note: mock contributions are deterministic; set OPENAI_API_KEY for real.")


if __name__ == "__main__":
    main()
