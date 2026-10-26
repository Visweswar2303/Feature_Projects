"""Evaluation harness for Negotiation / Market Agents.

Metrics:
  - settles_in_zone  : when a zone of agreement exists, a deal lands within it
  - deadlock_on_gap  : when no zone exists, outcome is no_deal
  - rationality_ok   : deal price respects both reservations
  - avg_rounds       : offers exchanged

Run: python -m app.eval   [--json]
This logic is deterministic regardless of LLM mode (it's a bargaining protocol).
"""
from __future__ import annotations

import argparse
import json

from .agent import run_negotiation


# (name, seller_reserve, buyer_reserve, expect_deal)
CASES = [
    ("overlap zone [90,120]", 90.0, 120.0, True),
    ("overlap zone [50,200]", 50.0, 200.0, True),
    ("no overlap (seller 150 > buyer 100)", 150.0, 100.0, False),
]


def evaluate(max_rounds: int = 8) -> dict:
    per_case = []
    for name, sr, br, expect_deal in CASES:
        tr = run_negotiation(name, max_rounds=max_rounds,
                             seller_reserve=sr, buyer_reserve=br)
        deal = tr.outcome == "deal"
        in_zone = (deal and sr <= (tr.deal_price or -1) <= br)
        rationality = (not deal) or (tr.deal_price >= sr and tr.deal_price <= br)
        per_case.append({
            "case": name,
            "outcome": tr.outcome,
            "deal_price": tr.deal_price,
            "correct_outcome": deal == expect_deal,
            "settles_in_zone": in_zone if expect_deal else (tr.outcome == "no_deal"),
            "rationality_ok": rationality,
            "rounds": len(tr.offers),
        })
    n = len(per_case)
    return {
        "n_cases": n,
        "llm_mode": _mode(),
        "correct_outcome_rate": round(sum(c["correct_outcome"] for c in per_case) / n, 3),
        "zone_rate": round(sum(c["settles_in_zone"] for c in per_case) / n, 3),
        "rationality_rate": round(sum(c["rationality_ok"] for c in per_case) / n, 3),
        "per_case": per_case,
    }


def _mode() -> str:
    from .llm import LLMClient
    return LLMClient().mode


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--json", action="store_true")
    args = ap.parse_args(); rep = evaluate()
    if args.json:
        print(json.dumps(rep, indent=2)); return
    print(f"Negotiation eval (mode={rep['llm_mode']}, n={rep['n_cases']})")
    print(f"  correct_outcome_rate : {rep['correct_outcome_rate']}")
    print(f"  zone_rate            : {rep['zone_rate']}")
    print(f"  rationality_rate     : {rep['rationality_rate']}")
    print("  note: the bargaining protocol is deterministic; LLM mode does not change outcomes.")


if __name__ == "__main__":
    main()
