"""Evaluation harness for the Checkpointing & Recovery System.

Asserts: run completes after a crash+resume, the committed side effect was
applied exactly once (idempotent recovery), and rewind to an earlier
checkpoint works. Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import run_agent


def evaluate() -> dict:
    r = run_agent("run with a crash")
    return {
        "llm_mode": r["llm_mode"],
        "final_done": r["final_done"],
        "commit_applied_once": r["commit_count"] == 1,
        "commit_count": r["commit_count"],
        "rewind_ok": r["rewind_ok"],
        "recovered": r["final_done"] and r["commit_count"] == 1 and r["rewind_ok"],
    }


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Checkpoint/recovery eval  (mode={rep['llm_mode']})")
    for k, v in rep.items():
        if k != "llm_mode":
            print(f"  {k:22s}: {v}")
    print("  note: checkpoints persist to REAL sqlite; resume/idempotency/rewind are key-independent.")


if __name__ == "__main__":
    main()
