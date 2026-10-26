"""Evaluation harness for the Conversational Agent with Tools.

Metrics:
  - act_decision_accuracy    : act-vs-answer classifier vs gold labels (key-independent)
  - unnecessary_tool_rate    : chit-chat turns that wrongly triggered the tool loop
  - pin_retention            : does a pinned entity survive forced history compaction?
                               (key-independent structural test)

Run:  python -m app.eval  [--json]
The classifier + compaction metrics are key-independent (REAL in mock mode);
answer quality needs a key.
"""
from __future__ import annotations

import argparse
import json

from .agent import needs_tool, Session, compact, _SESSIONS, chat

# (turn, should_use_tool)
CLASSIFIER_CASES = [
    ("What is 24 * 7 + 100?", True),
    ("search the web for python news", True),
    ("hello, how are you?", False),
    ("thanks, that's helpful", False),
    ("what's the current weather in Paris", True),
    ("tell me a short joke", False),
]


def _pin_retention_test() -> bool:
    """Force compaction and confirm a pinned entity is still present."""
    sid = "_evaltest"
    _SESSIONS.pop(sid, None)
    # seed a pinned fact + lots of filler turns to exceed the budget
    chat("My name is Zebediah", session=sid)
    for i in range(12):
        chat(f"filler turn number {i} with some words to grow the history", session=sid)
    sess = _SESSIONS[sid]
    return "name" in sess.entities and sess.entities.get("name") == "Zebediah"


def evaluate() -> dict:
    correct = sum(1 for t, g in CLASSIFIER_CASES if needs_tool(t) == g)
    unnecessary = sum(1 for t, g in CLASSIFIER_CASES if needs_tool(t) and not g)
    n_chitchat = sum(1 for _, g in CLASSIFIER_CASES if not g)
    return {
        "n_cases": len(CLASSIFIER_CASES),
        "act_decision_accuracy": round(correct / len(CLASSIFIER_CASES), 3),
        "unnecessary_tool_rate": round(unnecessary / max(1, n_chitchat), 3),
        "pin_retention": _pin_retention_test(),
        "per_case": [{"turn": t, "gold_tool": g, "pred_tool": needs_tool(t)}
                     for t, g in CLASSIFIER_CASES],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = evaluate()
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print("Conversational agent evaluation  [classifier+compaction metrics are key-independent]")
    print(f"  act_decision_accuracy : {rep['act_decision_accuracy']}")
    print(f"  unnecessary_tool_rate : {rep['unnecessary_tool_rate']}")
    print(f"  pin_retention         : {rep['pin_retention']}  (pinned entity survived compaction)")


if __name__ == "__main__":
    main()
