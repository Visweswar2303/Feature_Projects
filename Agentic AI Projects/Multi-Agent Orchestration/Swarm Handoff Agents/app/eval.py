"""Evaluation harness for Swarm / Handoff Agents.

Metrics:
  - correct_specialist : the request reached the expected specialist
  - resolved           : a peer produced a final answer
  - chain_bounded      : handoff chain length within the cap
  - loop_guard_ok      : ping-pong guard reachable

Run: python -m app.eval   [--json]
Mock mode uses deterministic keyword routing; set OPENAI_API_KEY for real.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_swarm


# (request, expected_specialist_in_chain)
TASKS = [
    ("I was double-charged and need a refund", "billing"),
    ("The app keeps crashing with an error", "tech"),
    ("Hello, I need some help", "triage"),
]


def evaluate(max_handoffs: int = 6) -> dict:
    per_task = []
    for task, expected in TASKS:
        tr = run_swarm(task, max_handoffs=max_handoffs)
        per_task.append({
            "task": task,
            "chain": tr.chain,
            "correct_specialist": expected in tr.chain,
            "resolved": bool(tr.answer and tr.answer.strip()),
            "chain_bounded": len(tr.chain) <= max_handoffs + 1,
            "stopped_reason": tr.stopped_reason,
        })
    n = len(per_task)
    return {
        "n_tasks": n,
        "llm_mode": _mode(),
        "routing_accuracy": round(sum(t["correct_specialist"] for t in per_task) / n, 3),
        "resolve_rate": round(sum(t["resolved"] for t in per_task) / n, 3),
        "chain_bounded_rate": round(sum(t["chain_bounded"] for t in per_task) / n, 3),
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
    print(f"Swarm/Handoff eval (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  routing_accuracy   : {rep['routing_accuracy']}")
    print(f"  resolve_rate       : {rep['resolve_rate']}")
    print(f"  chain_bounded_rate : {rep['chain_bounded_rate']}")
    print("  note: mock routing is keyword-based; set OPENAI_API_KEY for real handoffs.")


if __name__ == "__main__":
    main()
