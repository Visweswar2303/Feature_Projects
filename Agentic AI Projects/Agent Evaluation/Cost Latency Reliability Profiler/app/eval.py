"""Evaluation harness for the Cost/Latency/Reliability Profiler.

Verifies: a profile is produced with real timing+tokens, and a SEEDED
regression (vs an artificially-cheap baseline) is flagged. Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from . import agent as A


def evaluate() -> dict:
    # normal profile vs the module baseline
    base_profile = A.profile()

    # seed a regression: temporarily tighten the baseline so current looks worse
    saved = A.BASELINE.copy()
    A.BASELINE.update({"cost_usd": base_profile["cost_usd"] / 10 or 1e-9,
                       "latency_p95_ms": max(0.001, base_profile["latency_p95_ms"] / 10),
                       "avg_steps": 1.0})
    seeded = A.profile()
    A.BASELINE.clear(); A.BASELINE.update(saved)  # restore

    return {
        "llm_mode": base_profile["llm_mode"],
        "n_calls": base_profile["n_calls"],
        "latency_p50_ms": base_profile["latency_p50_ms"],
        "latency_p95_ms": base_profile["latency_p95_ms"],
        "tokens_in": base_profile["tokens_in"],
        "tokens_out": base_profile["tokens_out"],
        "cost_usd": base_profile["cost_usd"],
        "reliability": base_profile["reliability"],
        "profile_produced": base_profile["n_calls"] > 0 and base_profile["tokens_in"] >= 0,
        "seeded_regression_flagged": len(seeded["regressions"]) > 0,
        "seeded_regressions": seeded["regressions"],
    }


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Profiler eval  (mode={rep['llm_mode']}, n={rep['n_calls']})")
    print(f"  latency p50/p95 ms : {rep['latency_p50_ms']} / {rep['latency_p95_ms']}")
    print(f"  tokens in/out      : {rep['tokens_in']} / {rep['tokens_out']}")
    print(f"  cost_usd           : {rep['cost_usd']}")
    print(f"  reliability        : {rep['reliability']}")
    print(f"  profile_produced   : {rep['profile_produced']}")
    print(f"  seeded_regression_flagged : {rep['seeded_regression_flagged']}  {rep['seeded_regressions']}")
    print("  note: timing+tokens are real in mock mode; cost uses an illustrative price table.")


if __name__ == "__main__":
    main()
