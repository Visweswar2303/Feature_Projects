"""Evaluation harness for the Debate/Critic system.

Metrics:
  - produces_verdict : judge returns a non-empty final answer
  - convergence_rate : fraction of tasks that converge before the round cap
  - avg_rounds       : debate rounds run
  - critic_engaged   : critic produced >=1 substantive critique

Run: python -m app.eval   [--json]
Mock mode produces deterministic debate text (no real disagreement); set
OPENAI_API_KEY for a real measurement of answer correction over rounds.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_debate


TASKS = [
    "Is 17 a prime number? Explain.",
    "Which is larger, 3^4 or 4^3?",
]


def evaluate(max_rounds: int = 3) -> dict:
    per_task = []
    for task in TASKS:
        tr = run_debate(task, max_rounds=max_rounds)
        critic_turns = [t for t in tr.turns if t.role == "critic"]
        per_task.append({
            "task": task,
            "produces_verdict": bool(tr.answer and tr.answer.strip()),
            "converged": tr.converged,
            "rounds": tr.rounds_run,
            "critic_engaged": len(critic_turns) >= 1,
        })
    n = len(per_task)
    return {
        "n_tasks": n,
        "llm_mode": _mode(),
        "verdict_rate": round(sum(t["produces_verdict"] for t in per_task) / n, 3),
        "convergence_rate": round(sum(t["converged"] for t in per_task) / n, 3),
        "avg_rounds": round(sum(t["rounds"] for t in per_task) / n, 2),
        "critic_engaged_rate": round(sum(t["critic_engaged"] for t in per_task) / n, 3),
        "per_task": per_task,
    }


def _mode() -> str:
    from .llm import LLMClient
    return LLMClient().mode


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Debate/Critic eval (mode={rep['llm_mode']}, n={rep['n_tasks']})")
    print(f"  verdict_rate        : {rep['verdict_rate']}")
    print(f"  convergence_rate    : {rep['convergence_rate']}")
    print(f"  avg_rounds          : {rep['avg_rounds']}")
    print(f"  critic_engaged_rate : {rep['critic_engaged_rate']}")
    print("  note: mock debate text is deterministic (no real disagreement); "
          "set OPENAI_API_KEY to measure answer correction over rounds.")


if __name__ == "__main__":
    main()
