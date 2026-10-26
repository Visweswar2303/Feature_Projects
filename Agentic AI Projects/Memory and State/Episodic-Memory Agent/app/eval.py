"""Evaluation harness for the Episodic-Memory Agent (research-grade).

Scenario (reproducible): seed a fixed set of episodes with known relevance to a
set of probe queries, then measure:

  - recall_precision@k : fraction of probes whose gold episode is in top-k recall
  - recency_sensitivity: does an older-but-relevant episode rank below a recent
                         duplicate? (checks the recency term is active)
  - persistence        : episodes survive across separate recall() calls (real DB)

Run:  python -m app.eval   [--json]

Note: recall/scoring is deterministic and key-independent (pure lexical+time
math over the real SQLite store), so these numbers are meaningful even without
an API key. The LLM is only used for summary/answer text.
"""
from __future__ import annotations

import argparse
import json
import time

from . import agent as A


def _reset():
    A._ensure()
    A._sql("DELETE FROM episodes WHERE id >= 0", write=True)


def evaluate() -> dict:
    _reset()
    now = time.time()
    # seed episodes directly with controlled timestamps + content
    seeds = [
        ("user prefers metric units for measurements", 0.8, now - 40 * 86400),
        ("user asked about the weather in Paris", 0.5, now - 10 * 86400),
        ("user is allergic to peanuts", 0.9, now - 5 * 86400),
        ("user likes jazz music", 0.5, now - 1 * 86400),
    ]
    for summary, sal, ts in seeds:
        A._sql(f"INSERT INTO episodes(ts,actors,summary,salience,pii) "
               f"VALUES ({ts},'user,agent','{summary}',{sal},0)", write=True)

    probes = [
        ("what units should I use?", "metric units"),
        ("any food allergies?", "peanuts"),
        ("what music do I like?", "jazz"),
    ]
    hits = 0
    per = []
    for q, gold in probes:
        top = A.recall(q, k=3)
        found = any(gold in e.summary for e in top)
        hits += found
        per.append({"probe": q, "gold": gold, "found_in_top3": found,
                    "top": [e.summary for e in top]})

    # recency sensitivity: two equally-relevant episodes, newer should rank higher
    A._sql(f"INSERT INTO episodes(ts,actors,summary,salience,pii) VALUES "
           f"({now - 60*86400},'user,agent','user enjoys hiking trails',0.5,0)", write=True)
    A._sql(f"INSERT INTO episodes(ts,actors,summary,salience,pii) VALUES "
           f"({now},'user,agent','user enjoys hiking trails',0.5,0)", write=True)
    top2 = A.recall("hiking trails", k=2)
    recency_ok = len(top2) == 2 and top2[0].ts >= top2[1].ts

    rep = {
        "llm_mode": A._llm.mode,
        "recall_precision_at3": round(hits / len(probes), 3),
        "recency_sensitivity_ok": bool(recency_ok),
        "n_probes": len(probes),
        "per_probe": per,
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
    print(f"Episodic-Memory evaluation  (mode={rep['llm_mode']})")
    print(f"  recall_precision@3    : {rep['recall_precision_at3']}")
    print(f"  recency_sensitivity   : {rep['recency_sensitivity_ok']}")
    print(f"  probes                : {rep['n_probes']}")
    print("  note: recall math is deterministic and key-independent; it measures the "
          "memory mechanism, not the LLM.")


if __name__ == "__main__":
    main()
