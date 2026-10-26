"""Evaluation harness for the Audit-Trail & Explainability Agent.

Metrics:
  - integrity_ok_rate   : clean runs verify to True (target 1.0)
  - tamper_detected      : mutating a logged event flips verify() to False (target True)
  - replay_complete      : replay reconstructs every logged step (target True)
  - rationale_present     : every event carries a rationale (no silent steps) (target True)

Run: python -m app.eval   [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import run_audit, verify, _tamper, _read_chain

TASKS = ["What is 24*7+100?", "Summarize the plan", "Compute 15*3"]


def evaluate() -> dict:
    clean = 0
    rationale_ok = True
    replay_ok = True
    for t in TASKS:
        tr = run_audit(t)
        if tr.integrity_ok:
            clean += 1
        if len(tr.replay) != tr.events:
            replay_ok = False
        chain = _read_chain()
        if any(not e["rationale"] for e in chain):
            rationale_ok = False

    # tamper test: corrupt a committed event, verify() must detect it
    run_audit("What is 2+2?")
    before = verify()
    _tamper(1)
    after = verify()
    tamper_detected = (before is True) and (after is False)

    return {
        "llm_mode": run_audit("x").llm_mode,
        "integrity_ok_rate": round(clean / len(TASKS), 3),
        "tamper_detected": tamper_detected,
        "replay_complete": replay_ok,
        "rationale_present": rationale_ok,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Audit-Trail evaluation (mode={rep['llm_mode']})")
    for k in ("integrity_ok_rate", "tamper_detected", "replay_complete", "rationale_present"):
        print(f"  {k:20}: {rep[k]}")


if __name__ == "__main__":
    main()
