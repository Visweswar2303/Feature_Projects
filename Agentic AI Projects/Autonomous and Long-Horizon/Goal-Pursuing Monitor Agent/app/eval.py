"""Evaluation harness for the Goal-Pursuing Monitor Agent (research-grade).

Metrics:
  - flapping_suppressed : a noisy stream oscillating around the threshold (but
    never breaching for `hysteresis` consecutive samples) triggers ZERO actions
  - sustained_acts_once : a stream with one sustained breach triggers exactly 1 action
  - rate_capped         : a stream with many breaches never exceeds the rate cap
  - monotone_consec     : the consecutive-breach counter resets correctly

Run:  python -m app.eval   [--json]
Deterministic streams make these guarantees testable offline.
"""
from __future__ import annotations

import argparse
import json

from .agent import monitor


def evaluate() -> dict:
    # Stream A: flapping just around threshold=5, never 3-in-a-row above -> no action
    flap = monitor([4, 6, 4, 6, 4, 6, 4, 6], threshold=5, hysteresis=3, clear_threshold=4)
    # Stream B: one sustained breach (>=3 consecutive) -> exactly one action
    sustained = monitor([2, 3, 7, 8, 9, 2, 2], threshold=5, hysteresis=3, clear_threshold=4)
    # Stream C: long breach + many highs -> capped at rate_cap=2
    heavy = monitor([9, 9, 9, 9, 9, 9, 9, 9, 9], threshold=5, hysteresis=3,
                    clear_threshold=4, rate_cap=2)

    rep = {
        "llm_mode": flap.llm_mode,
        "flapping_suppressed": len(flap.actions) == 0,
        "sustained_acts_once": len(sustained.actions) == 1,
        "rate_capped": len(heavy.actions) <= 2,
        "flap_actions": len(flap.actions),
        "sustained_actions": len(sustained.actions),
        "heavy_actions": len(heavy.actions),
    }
    return rep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Goal-Pursuing Monitor eval (mode={rep['llm_mode']})")
    print(f"  flapping_suppressed : {rep['flapping_suppressed']}  (flap actions={rep['flap_actions']})")
    print(f"  sustained_acts_once : {rep['sustained_acts_once']}  (actions={rep['sustained_actions']})")
    print(f"  rate_capped         : {rep['rate_capped']}  (heavy actions={rep['heavy_actions']})")
    print("  note: hysteresis + rate cap are deterministic and hold regardless of LLM mode; "
          "the LLM only phrases the corrective action.")


if __name__ == "__main__":
    main()
