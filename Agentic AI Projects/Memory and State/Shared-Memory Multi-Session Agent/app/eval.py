"""Evaluation harness for the Shared-Memory Multi-Session Agent (research-grade).

Measures concurrency-control correctness (deterministic, key-independent):

  - no_lost_update  : two agents reading the same version then both writing
                      results in BOTH increments applied (CAS forces a retry),
                      not one overwriting the other
  - conflict_detected: the stale write raised a ConflictError (CAS working)
  - scope_isolation : an agent cannot read/write a key outside its scope
  - read_your_writes: after a write, a read returns the new value+version

Run:  python -m app.eval   [--json]
"""
from __future__ import annotations

import argparse
import json

from . import agent as A


def _reset():
    A._ensure()
    A._sql("DELETE FROM shared_kv WHERE key >= ''", write=True)


def evaluate() -> dict:
    _reset()

    # --- lost-update test via CAS -----------------------------------------
    A.write("counter", "0", 0, agent="init")
    va, ver_a = A.read("counter", "A")
    vb, ver_b = A.read("counter", "B")
    A.write("counter", str(int(va) + 1), ver_a, agent="A")      # v2
    conflict_detected = False
    try:
        A.write("counter", str(int(vb) + 1), ver_b, agent="B")  # stale
    except A.ConflictError:
        conflict_detected = True
        A.write_with_retry("counter", lambda x: str(int(x) + 1), agent="B")
    final, _ = A.read("counter", "A")
    no_lost_update = (final == "2")

    # --- read-your-writes --------------------------------------------------
    nv = A.write("doc", "hello", 0, agent="A")
    ryw_val, ryw_ver = A.read("doc", "A")
    read_your_writes = (ryw_val == "hello" and ryw_ver == nv)

    # --- scope isolation ---------------------------------------------------
    A.write("secret", "classified", 0, agent="A", scope="teamA")
    scope_isolation = False
    try:
        A.read("secret", agent="B", scope="teamB")
    except PermissionError:
        scope_isolation = True

    rep = {
        "llm_mode": A._llm.mode,
        "no_lost_update": bool(no_lost_update),
        "conflict_detected": bool(conflict_detected),
        "read_your_writes": bool(read_your_writes),
        "scope_isolation": bool(scope_isolation),
        "final_counter": final,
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
    print(f"Shared-Memory evaluation  (mode={rep['llm_mode']})")
    print(f"  no_lost_update    : {rep['no_lost_update']}  (counter={rep['final_counter']})")
    print(f"  conflict_detected : {rep['conflict_detected']}")
    print(f"  read_your_writes  : {rep['read_your_writes']}")
    print(f"  scope_isolation   : {rep['scope_isolation']}")
    print("  note: CAS + scope logic is deterministic/key-independent (no LLM involved).")


if __name__ == "__main__":
    main()
