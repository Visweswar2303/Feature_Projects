"""Evaluation harness for the Working-Memory & Context Manager (research-grade).

Measures the context contract under budget pressure (deterministic, key-free):

  - pinned_preserved  : pinned segments survive assembly even when over budget
  - key_fact_present  : the pinned KEY FACT string is in the assembled context
  - eviction_happened : at least one low-priority segment was compressed/paged
  - budget_respected  : non-pinned content fits the budget (pinned may exceed by
                        design, but nothing non-pinned pushes past it)

Run:  python -m app.eval   [--json]
"""
from __future__ import annotations

import argparse
import json

from . import agent as A


def evaluate() -> dict:
    segs = [
        A.Segment("system", "You are careful."),
        A.Segment("goal", "GOAL: produce a billing summary", pinned=True),
        A.Segment("pinned", "KEY FACT: account id ACC-42 must not be lost.", pinned=True),
        A.Segment("recent", "long recent dialogue about billing and refunds " * 8),
        A.Segment("recalled", "memory of preferences " * 10),
        A.Segment("tool", "RAW TOOL DUMP " + ("x " * 60)),
        A.Segment("scratchpad", "scratch reasoning " * 12),
    ]
    budget = 60
    r = A.assemble(segs, budget=budget)
    pinned_preserved = "goal*" in r["included"] and "pinned*" in r["included"]
    key_fact = "ACC-42" in r["context"]
    eviction = bool(r["compressed"] or r["paged_out"])

    # the ASSEMBLED total minus pinned content must fit the budget
    # (pinned may push the grand total over by design; non-pinned must not).
    pinned_tokens = sum(A._toks(s.content) for s in segs if s.pinned)
    nonpinned_assembled = max(0, r["tokens"] - pinned_tokens)
    budget_respected = nonpinned_assembled <= budget

    rep = {
        "llm_mode": A._llm.mode,
        "pinned_preserved": bool(pinned_preserved),
        "key_fact_present": bool(key_fact),
        "eviction_happened": bool(eviction),
        "budget_respected_nonpinned": bool(budget_respected),
        "assembled_tokens": r["tokens"],
        "budget": budget,
        "compressed": r["compressed"],
        "paged_out": r["paged_out"],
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
    print(f"Working-Memory evaluation  (mode={rep['llm_mode']})")
    print(f"  pinned_preserved          : {rep['pinned_preserved']}")
    print(f"  key_fact_present          : {rep['key_fact_present']}")
    print(f"  eviction_happened         : {rep['eviction_happened']}")
    print(f"  budget_respected_nonpinned: {rep['budget_respected_nonpinned']}")
    print(f"  assembled_tokens/budget   : {rep['assembled_tokens']}/{rep['budget']}")
    print("  note: token accounting + eviction are deterministic/key-independent.")


if __name__ == "__main__":
    main()
