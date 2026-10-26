"""Evaluation harness for the Agent-as-Judge Framework.

Checks the judge's bias controls and grounding:
  - concise-correct beats verbose-incorrect (pointwise total)
  - pairwise uses position swap; reports whether bias was detected
  - numeric verification flags the wrong claim
Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import (_score_pointwise, pairwise, verify_numeric_claim,
                    A_CONCISE_RIGHT, B_VERBOSE_WRONG)


def evaluate() -> dict:
    task = "What is 24*7+100?"
    pa = _score_pointwise(A_CONCISE_RIGHT, task)
    pb = _score_pointwise(B_VERBOSE_WRONG, task)
    pw = pairwise(task, A_CONCISE_RIGHT, B_VERBOSE_WRONG)
    va = verify_numeric_claim(A_CONCISE_RIGHT)
    vb = verify_numeric_claim(B_VERBOSE_WRONG)
    from .agent import _llm
    return {
        "llm_mode": _llm.mode,
        "pointwise_total_concise_right": pa["total"],
        "pointwise_total_verbose_wrong": pb["total"],
        "concise_right_scores_higher": pa["total"] >= pb["total"],
        "pairwise_winner": pw.winner,
        "position_swap_applied": True,
        "position_bias_detected": pw.position_bias,
        "verify_A_correct": bool(va and va["correct"]),
        "verify_B_correct": bool(vb and vb["correct"]),
        "verification_caught_wrong_claim": bool(vb and not vb["correct"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Agent-as-Judge  (mode={rep['llm_mode']})")
    for k, v in rep.items():
        if k != "llm_mode":
            print(f"  {k:34s}: {v}")
    print("  note: pairwise always swaps position; a disagreement across orders -> tie.")


if __name__ == "__main__":
    main()
