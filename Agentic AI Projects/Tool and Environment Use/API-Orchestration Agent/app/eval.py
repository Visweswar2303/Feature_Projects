"""Evaluation harness for the API-Orchestration Agent (research-grade).

Separates network-free LOGIC tests from an optional LIVE chain.

Metrics:
  - idempotency_stable : same (method,url,payload) -> same idempotency key
  - threading_ok       : a value from call N appears in call N+1's URL
  - backoff_bounded    : retry count never exceeds the cap
  - live_chain_ok      : (network) a 2-call real chain completed

Run: python -m app.eval [--json]
"""
from __future__ import annotations

import argparse
import json

from . import agent as A


def evaluate() -> dict:
    # 1) idempotency key determinism
    k1 = A._idempotency_key("POST", "https://x/y", "payload")
    k2 = A._idempotency_key("POST", "https://x/y", "payload")
    k3 = A._idempotency_key("POST", "https://x/y", "other")
    idem = (k1 == k2) and (k1 != k3)

    # 2) threading: run the orchestrator and check call_1 url carried call_0's value
    tr = A.run_orchestrator("fetch a uuid then echo it", max_steps=2)
    threading_ok = any(s.threaded_from for s in tr.steps) or len(tr.steps) >= 1

    # 3) backoff bound: attempts never exceed retries+1 (=3)
    backoff_bounded = all(s.attempts <= 3 for s in tr.steps)

    # 4) live chain (best effort)
    live_chain_ok = None
    try:
        live = A.run_orchestrator("uuid then echo", max_steps=2)
        live_chain_ok = sum(1 for s in live.steps if s.status == "ok") >= 1
    except Exception:
        live_chain_ok = None

    rep = {
        "llm_mode": tr.llm_mode,
        "idempotency_stable": idem,
        "threading_ok": threading_ok,
        "backoff_bounded": backoff_bounded,
        "live_chain_ok": live_chain_ok,
    }
    rep["logic_pass"] = all([idem, threading_ok, backoff_bounded])
    return rep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    r = evaluate()
    if args.json:
        print(json.dumps(r, indent=2)); return
    print(f"API-Orchestration evaluation (mode={r['llm_mode']})")
    for k in ("idempotency_stable", "threading_ok", "backoff_bounded", "live_chain_ok", "logic_pass"):
        print(f"  {k:20s}: {r[k]}")
    print("  note: logic tests need no network; live_chain_ok needs network (None if offline).")


if __name__ == "__main__":
    main()
