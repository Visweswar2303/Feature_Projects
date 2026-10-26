"""Evaluation harness for the Tool-Use Router Agent.

Metrics:
  - routing_recall@k : fraction of tasks whose EXPECTED tool is in the top-k
                       candidate set (the core router quality metric)
  - token_savings    : mean 1 - routed_spec_tokens/full_spec_tokens
  - avg_reroutes     : mean reroute events

Run:  python -m app.eval  [--json] [--k N]
Routing metrics are key-independent (the retriever is lexical), so these numbers
are REAL even in mock mode. Outcome quality still needs a key.
"""
from __future__ import annotations

import argparse
import json
import statistics as stats

from .agent import route, run_router, ALL_TOOLS, _spec_token_estimate

# (task, expected_tool)
TASKS = [
    ("What is 24 * 7 + 100?", "calculator"),
    ("Run some python to compute factorial of 6", "run_python"),
    ("Search the web for the capital of France", "web_search"),
    ("Fetch the text at https://example.com", "web_fetch"),
    ("Query the users table with SQL", "sqlite_query"),
    ("Write a file called notes.txt", "fs_write"),
]


def evaluate(k: int = 4) -> dict:
    full_tokens = _spec_token_estimate(ALL_TOOLS)
    per = []
    hits = 0
    savings = []
    for task, exp in TASKS:
        cands = [n for n, _ in route(task, ALL_TOOLS, k=k)]
        hit = exp in cands
        hits += hit
        routed_tokens = _spec_token_estimate(cands)
        sv = 1 - routed_tokens / full_tokens if full_tokens else 0.0
        savings.append(sv)
        per.append({"task": task, "expected": exp, "candidates": cands,
                    "recall_hit": hit, "token_savings": round(sv, 3)})
    return {
        "n_tasks": len(TASKS), "k": k,
        "routing_recall@k": round(hits / len(TASKS), 3),
        "mean_token_savings": round(stats.mean(savings), 3),
        "per_task": per,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--k", type=int, default=4)
    a = ap.parse_args()
    rep = evaluate(k=a.k)
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Router evaluation (k={rep['k']}, n={rep['n_tasks']})  [routing metrics are key-independent]")
    print(f"  routing_recall@k   : {rep['routing_recall@k']}")
    print(f"  mean_token_savings : {rep['mean_token_savings']}")
    for p in rep["per_task"]:
        mark = "ok " if p["recall_hit"] else "MISS"
        print(f"    [{mark}] {p['expected']:12s} in {p['candidates']}")


if __name__ == "__main__":
    main()
