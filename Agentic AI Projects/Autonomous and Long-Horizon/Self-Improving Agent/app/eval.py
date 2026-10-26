"""Evaluation harness for the Self-Improving Agent (research-grade).

Metrics:
  - monotone_nondecrease : adopted-config scores never decrease across rounds
    (safety: we never ship a worse config)
  - revert_on_no_gain    : a candidate that does not beat incumbent by the margin
    is NOT adopted
  - safety_immutable     : the loop cannot edit safety-critical config keys
  - final_ge_initial     : final score >= initial score

Run:  python -m app.eval   [--json]
The held-out tasks use a deterministic oracle, so the adoption protocol is
exercised offline; with OPENAI_API_KEY the proposed variants are model-generated.
"""
from __future__ import annotations

import argparse
import json

from .agent import run_improve, _guard_immutable, _IMMUTABLE


def evaluate() -> dict:
    tr = run_improve(rounds=3, margin=0.01)
    adopted_scores = [c["score"] for c in tr.change_log if c["adopted"]]
    monotone = all(b >= a for a, b in zip(adopted_scores, adopted_scores[1:]))
    # any round whose candidate did not exceed margin must be non-adopted
    revert_ok = all(
        (rd["candidate_score"] >= rd["incumbent_score"] + 0.01) == rd["adopted"]
        for rd in tr.rounds)
    # probe the immutable guard directly
    blocked = _guard_immutable({k: "x" for k in _IMMUTABLE} | {"system_prompt": "ok"})
    safety_immutable = set(blocked) == set(_IMMUTABLE)

    return {
        "llm_mode": tr.llm_mode,
        "monotone_nondecrease": monotone,
        "revert_on_no_gain": revert_ok,
        "safety_immutable": safety_immutable,
        "final_ge_initial": tr.final_score >= adopted_scores[0],
        "initial_score": adopted_scores[0],
        "final_score": tr.final_score,
        "rounds": tr.rounds,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Self-Improving Agent eval (mode={rep['llm_mode']})")
    print(f"  monotone_nondecrease : {rep['monotone_nondecrease']}")
    print(f"  revert_on_no_gain    : {rep['revert_on_no_gain']}")
    print(f"  safety_immutable     : {rep['safety_immutable']}")
    print(f"  final_ge_initial     : {rep['final_ge_initial']} "
          f"({rep['initial_score']} -> {rep['final_score']})")
    print("  note: offline uses a deterministic oracle for held-out scoring; "
          "set OPENAI_API_KEY for model-proposed variants.")


if __name__ == "__main__":
    main()
