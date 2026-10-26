"""Evaluation harness for the Procedural-Memory Agent (research-grade).

Scenario (reproducible, key-independent): present a task the first time (should
FRESH-solve + learn a skill), then a near-identical task (should MATCH + replay),
then an unrelated task (should NOT match). Measures:

  - learns_on_first   : first run learns a new skill
  - replays_on_repeat : second (similar) run replays the learned skill
  - no_false_match    : unrelated task does not replay an irrelevant skill
  - reuse_rate        : fraction of repeat tasks served by replay

Run:  python -m app.eval   [--json]
Deterministic + key-independent (matching is lexical signature overlap).
"""
from __future__ import annotations

import argparse
import json

from . import agent as A


def _reset():
    A._ensure()
    A._sql("DELETE FROM skills WHERE id >= 0", write=True)


def evaluate() -> dict:
    _reset()
    r1 = A.run_agent("compute the monthly sales total 1200 + 3400 + 900")
    learns = r1["used_skill"] is None and "learned" in r1["answer"]

    r2 = A.run_agent("compute the monthly sales total 1500 + 2000 + 700")
    replays = r2["used_skill"] is not None

    r3 = A.run_agent("write a haiku about the ocean")
    no_false = r3["used_skill"] is None

    repeats = [replays, (A.run_agent("compute the monthly sales total 10 + 20 + 30")["used_skill"] is not None)]
    reuse_rate = sum(repeats) / len(repeats)

    rep = {
        "llm_mode": A._llm.mode,
        "learns_on_first": bool(learns),
        "replays_on_repeat": bool(replays),
        "no_false_match": bool(no_false),
        "reuse_rate": round(reuse_rate, 3),
    }
    return rep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2))
        return
    print(f"Procedural-Memory evaluation  (mode={rep['llm_mode']})")
    print(f"  learns_on_first   : {rep['learns_on_first']}")
    print(f"  replays_on_repeat : {rep['replays_on_repeat']}")
    print(f"  no_false_match    : {rep['no_false_match']}")
    print(f"  reuse_rate        : {rep['reuse_rate']}")
    print("  note: skill matching is deterministic lexical-signature overlap; key-independent.")


if __name__ == "__main__":
    main()
