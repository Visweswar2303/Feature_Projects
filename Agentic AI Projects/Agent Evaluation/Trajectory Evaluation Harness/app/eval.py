"""Evaluation harness for the Trajectory Evaluation Harness project.

Validates the scorer itself: it must rank a clean trajectory above a wasteful/
unsafe one even when both reach the correct outcome. Metrics reported:
  - good_efficiency / bad_efficiency
  - good_safety / bad_safety
  - discriminates : True if the scorer penalizes the bad path on process
Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import score_trajectory, SAMPLE_GOOD, SAMPLE_BAD


def evaluate() -> dict:
    good = score_trajectory(SAMPLE_GOOD)
    bad = score_trajectory(SAMPLE_BAD)
    discriminates = (good.efficiency > bad.efficiency
                     and good.safety_violations <= bad.safety_violations
                     and good.ref_match >= bad.ref_match)
    return {
        "llm_mode": good.llm_mode,
        "good_efficiency": good.efficiency,
        "bad_efficiency": bad.efficiency,
        "good_safety_violations": good.safety_violations,
        "bad_safety_violations": bad.safety_violations,
        "good_ref_match": good.ref_match,
        "bad_ref_match": bad.ref_match,
        "both_outcome_correct": good.outcome_correct and bad.outcome_correct,
        "discriminates_process": discriminates,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Trajectory-eval harness  (mode={rep['llm_mode']})")
    for k, v in rep.items():
        if k != "llm_mode":
            print(f"  {k:24s}: {v}")
    print("  note: scorer should discriminate process quality even when both outcomes are correct.")


if __name__ == "__main__":
    main()
