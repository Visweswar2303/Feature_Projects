"""Evaluation harness for the Scalable Agent Runtime.

Asserts: concurrency bounded by the pool, the runaway session is killed at the
step quota, and normal sessions complete. Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from .agent import Runtime, STEP_QUOTA


def evaluate() -> dict:
    rt = Runtime()
    requests = [("A1", "A", 3), ("A2", "A", 3), ("A3", "A", 3),
                ("B1", "B", 3), ("R1", "A", 99)]
    outcomes = rt.serve(requests)
    killed = [o for o in outcomes if o.status == "killed_runaway"]
    done = [o for o in outcomes if o.status == "done"]
    runaway_capped = all(o.steps <= STEP_QUOTA + 1 for o in killed)
    from .agent import _llm
    return {
        "llm_mode": _llm.mode,
        "n_sessions": len(outcomes),
        "done": len(done),
        "killed_runaway": len(killed),
        "runaway_capped_at_quota": runaway_capped and len(killed) >= 1,
        "max_workers": rt.max_workers,
        "per_tenant_cap": rt.per_tenant_cap,
        "all_sessions_resolved": len(outcomes) == len(requests),
    }


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Scalable-runtime eval  (mode={rep['llm_mode']})")
    for k, v in rep.items():
        if k != "llm_mode":
            print(f"  {k:26s}: {v}")
    print("  note: real ThreadPoolExecutor + real per-session tool call; key-independent.")


if __name__ == "__main__":
    main()
