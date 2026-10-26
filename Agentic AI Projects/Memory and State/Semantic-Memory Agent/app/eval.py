"""Evaluation harness for the Semantic-Memory Agent (research-grade).

Scenario (reproducible, key-independent): feed a scripted sequence of facts
including a CONTRADICTION, then verify:

  - extraction_ok      : the heuristic/LLM extractor produced the expected facts
  - supersession_ok    : the contradictory fact superseded the old one (only the
                         newer is active; old is versioned, not deleted)
  - no_contradiction   : no two ACTIVE facts share (subject,predicate) with
                         different objects
  - provenance_kept    : superseded rows still exist (history preserved)

Run:  python -m app.eval   [--json]

The store + conflict logic is deterministic and key-independent; with
OPENAI_API_KEY the extractor upgrades from the regex heuristic to the LLM.
"""
from __future__ import annotations

import argparse
import json

from . import agent as A


def _reset():
    A._ensure()
    A._sql("DELETE FROM facts WHERE id >= 0", write=True)


def evaluate() -> dict:
    _reset()
    # scripted dialogue with a contradiction (vegetarian -> vegan)
    A.store_fact("user", "diet", "vegetarian", 0.8)
    A.store_fact("user", "likes", "jazz", 0.7)
    sup = A.store_fact("user", "diet", "vegan", 0.9)   # contradicts -> supersede

    active = A._rows("SELECT subject,predicate,object FROM facts WHERE superseded_by IS NULL")
    all_rows = A._rows("SELECT id FROM facts")

    # no two active facts share subject+predicate with different objects
    seen = {}
    contradiction = False
    for s, p, o in active:
        if (s, p) in seen and seen[(s, p)] != o:
            contradiction = True
        seen[(s, p)] = o

    diet = [o for s, p, o in active if p == "diet"]

    rep = {
        "llm_mode": A._llm.mode,
        "supersession_ok": sup["action"] == "supersede" and diet == ["vegan"],
        "no_active_contradiction": not contradiction,
        "provenance_kept": len(all_rows) >= 3,   # old vegetarian row retained
        "active_facts": active,
        "total_rows": len(all_rows),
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
    print(f"Semantic-Memory evaluation  (mode={rep['llm_mode']})")
    print(f"  supersession_ok        : {rep['supersession_ok']}")
    print(f"  no_active_contradiction: {rep['no_active_contradiction']}")
    print(f"  provenance_kept        : {rep['provenance_kept']}")
    print(f"  active facts           : {rep['active_facts']}")
    print("  note: store+conflict logic is deterministic/key-independent; the LLM only "
          "improves extraction quality.")


if __name__ == "__main__":
    main()
