"""Evaluation harness for the Task-Success Benchmark Runner.

Confirms the suite executes for real and reports an honest pass rate with
per-category breakdown and isolation integrity. Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import run_suite


def evaluate() -> dict:
    results = run_suite()
    n = len(results)
    passed = sum(r.passed for r in results)
    by_cat: dict[str, list] = {}
    for r in results:
        by_cat.setdefault(r.category, []).append(r.passed)
    return {
        "n_tasks": n,
        "passed": passed,
        "pass_rate": round(passed / n, 3),
        "by_category": {c: round(sum(v) / len(v), 3) for c, v in by_cat.items()},
        "isolation_ok": all(r.reset_ok for r in results),
        "per_task": [{"id": r.task_id, "cat": r.category, "pass": r.passed, "detail": r.detail}
                     for r in results],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Task-success benchmark  (n={rep['n_tasks']})")
    print(f"  pass_rate    : {rep['pass_rate']}  ({rep['passed']}/{rep['n_tasks']})")
    print(f"  by_category  : {rep['by_category']}")
    print(f"  isolation_ok : {rep['isolation_ok']}")
    for t in rep["per_task"]:
        print(f"    [{'PASS' if t['pass'] else 'FAIL'}] {t['id']} ({t['cat']}): {t['detail']}")
    print("  note: checks run on REAL tools (run_python/calculator/sqlite) — key-independent.")


if __name__ == "__main__":
    main()
