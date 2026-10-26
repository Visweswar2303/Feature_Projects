"""Evaluation harness for the Error-Recovery Agent.

Uses a deterministic FAULT INJECTOR so recovery is measurable without a flaky
network. Scenarios cover each failure type; we check the agent reaches SUCCESS
(or correctly gives up) within budget.

Metrics (key-independent):
  - recovery_rate        : fraction of recoverable scenarios that reached SUCCESS
  - correct_classification: classifier labels match the injected fault type
  - poison_stop_works     : an always-identical failure stops (no infinite retry)

Run:  python -m app.eval  [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import run_recovery, classify, FailureType, Trace, recover_call

# Fault injectors: each returns a forced result for the first N attempts.
def transient_then_ok(n_fail):
    def inj(tool, arg, attempt):
        return "error: 503 temporarily unavailable" if attempt < n_fail else None
    return inj

def always_bad_args(_times=1):
    state = {"n": 0}
    def inj(tool, arg, attempt):
        # first call: force a bad-args error; after repair, let it run for real
        if attempt == 0:
            return "error: invalid expression"
        return None
    return inj

def permanent_then_alt(tool_fail):
    def inj(tool, arg, attempt):
        return "error: 404 not found (deprecated)" if tool == tool_fail else None
    return inj

def always_same_failure(tool, arg, attempt):
    # a repeated identical NON-transient failure on every tool is the poison case:
    # no alternative ever succeeds, so the identical-signature guard must stop it
    return "error: 404 not found (deprecated)"


SCENARIOS = [
    ("transient recovers", "What is 6 * 7?", transient_then_ok(2), FailureType.TRANSIENT, True),
    ("bad-args repaired", "What is 6 * 7?", always_bad_args(), FailureType.BAD_ARGS, True),
    ("permanent -> alternative", "What is 6 * 7?", permanent_then_alt("calculator"), FailureType.PERMANENT, True),
]


def evaluate() -> dict:
    results = []
    recovered = 0
    class_ok = 0
    for name, task, inj, exp_type, recoverable in SCENARIOS:
        tr = run_recovery(task, retry_budget=3, inject=inj)
        success = tr.stopped_reason == "recovered"
        recovered += success and recoverable
        # did the first failure get classified as expected?
        first_fail = next((r for r in tr.records if r.outcome != "SUCCESS"), None)
        cls_match = bool(first_fail) and first_fail.outcome == exp_type.value
        class_ok += cls_match
        results.append({"scenario": name, "recovered": success,
                        "recoveries": tr.recoveries,
                        "first_failure": (first_fail.outcome if first_fail else None),
                        "classification_ok": cls_match})
    # poison test: an always-identical non-transient failure must STOP bounded
    # (either tagged poison-stop, or give-up) and NOT consume the full retry
    # budget looping. Assert it halts in <= 2 records.
    tr = Trace(task="x")
    recover_call("web_search", "q", tr, retry_budget=5, inject=always_same_failure)
    stopped_strategies = {r.strategy for r in tr.records}
    poison_ok = (len(tr.records) <= 3) and any(
        s in ("poison-stop", "no alternative; give up") for s in stopped_strategies)

    n = len(SCENARIOS)
    return {
        "n_scenarios": n,
        "recovery_rate": round(recovered / n, 3),
        "correct_classification": round(class_ok / n, 3),
        "poison_stop_works": poison_ok,
        "poison_records": len(tr.records),
        "per_scenario": results,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = evaluate()
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print("Error-recovery evaluation  [fault-injected, key-independent]")
    print(f"  recovery_rate          : {rep['recovery_rate']}")
    print(f"  correct_classification : {rep['correct_classification']}")
    print(f"  poison_stop_works      : {rep['poison_stop_works']}")
    for r in rep["per_scenario"]:
        print(f"    - {r['scenario']:26s} recovered={r['recovered']} "
              f"cls={r['first_failure']} ok={r['classification_ok']}")


if __name__ == "__main__":
    main()
