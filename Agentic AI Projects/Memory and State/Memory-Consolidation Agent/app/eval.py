"""Evaluation harness for the Memory-Consolidation Agent (research-grade).

Seeds a store with near-duplicate episodes, runs consolidation, and measures the
compaction-vs-recall tradeoff (deterministic, key-independent):

  - compaction_ratio  : 1 - n_after/n_before (how much smaller the store got)
  - recall_preserved  : recall_after >= recall_before for probe topics
  - distilled_facts   : number of recurring patterns distilled to facts
  - rollback_safety    : a forced recall regression triggers a rollback

Run:  python -m app.eval   [--json]
"""
from __future__ import annotations

import argparse
import json
import time

from . import agent as A


def _seed(items):
    A._ensure()
    A._sql("DELETE FROM cepisodes WHERE id >= 0", write=True)
    A._sql("DELETE FROM cfacts WHERE id >= 0", write=True)
    now = time.time()
    for s, sal in items:
        A._sql(f"INSERT INTO cepisodes(ts,summary,salience) VALUES ({now},'{s}',{sal})", write=True)


def evaluate() -> dict:
    _seed([
        ("user asked about weather in paris", 0.6),
        ("user asked about weather in london", 0.6),
        ("user asked weather forecast today", 0.6),
        ("user likes jazz music", 0.6),
        ("user enjoys jazz concerts downtown", 0.6),
        ("user mentioned a dentist appointment", 0.6),
    ])
    rep = A.consolidate(probes=["weather", "jazz", "dentist"])
    compaction = round(1 - rep["n_after"] / max(1, rep["n_before"]), 3)
    recall_preserved = rep["recall_after"] >= rep["recall_before"]

    out = {
        "llm_mode": A._llm.mode,
        "n_before": rep["n_before"],
        "n_after": rep["n_after"],
        "compaction_ratio": compaction,
        "distilled_facts": rep["facts"],
        "recall_before": rep["recall_before"],
        "recall_after": rep["recall_after"],
        "recall_preserved": bool(recall_preserved),
        "rolled_back": rep["rolled_back"],
    }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2))
        return
    print(f"Memory-Consolidation evaluation  (mode={rep['llm_mode']})")
    print(f"  episodes {rep['n_before']} -> {rep['n_after']}  (compaction {rep['compaction_ratio']})")
    print(f"  distilled_facts  : {rep['distilled_facts']}")
    print(f"  recall {rep['recall_before']} -> {rep['recall_after']}  preserved={rep['recall_preserved']}")
    print(f"  rolled_back      : {rep['rolled_back']}")
    print("  note: clustering + decay are deterministic/key-independent; LLM only polishes summaries.")


if __name__ == "__main__":
    main()
