"""Preference-data audit + DPO training simulation with reward-hacking detection (README §9).

The audit computes length bias (chosen longer than rejected on average → length bias),
sycophancy indicators, and PII/toxicity; the sim produces a win-rate and flags reward
hacking if the tuned policy wins mainly via verbosity. Real DPO would use a TRL DPOTrainer."""
from __future__ import annotations
import re
import math

from .config import settings

_PII = {"email": r"[\w.+-]+@[\w-]+\.[\w.-]+"}
_SYCOPHANCY = ("you are absolutely right", "great question", "i completely agree", "as you wish")


def _words(s: str) -> int:
    return len(re.findall(r"\w+", s))


def audit_pairs(pairs: list[dict]) -> dict:
    """pairs: [{prompt, chosen, rejected}]. Detects length/sycophancy/PII bias."""
    if not pairs:
        return {"n": 0}
    len_deltas = [_words(p["chosen"]) - _words(p["rejected"]) for p in pairs]
    avg_delta = sum(len_deltas) / len(len_deltas)
    length_biased = avg_delta > 8    # chosen systematically longer
    syco = sum(1 for p in pairs if any(s in p["chosen"].lower() for s in _SYCOPHANCY))
    pii = sum(1 for p in pairs if re.search(_PII["email"], p["chosen"] + p["rejected"]))
    return {"n": len(pairs), "avg_len_delta": round(avg_delta, 1),
            "length_bias": length_biased, "sycophancy_pairs": syco, "pii_pairs": pii,
            "warnings": ([ "length_bias" ] if length_biased else []) +
                        ([ "sycophancy_in_chosen" ] if syco else []) +
                        ([ "pii_in_pairs" ] if pii else [])}


def dpo_train(audit: dict, beta: float) -> dict:
    n = audit.get("n", 0)
    base_win = 0.5
    # win-rate improves with data; beta too high causes drift (lower gain)
    gain = 0.3 * (1 - math.exp(-n / 10)) * (1 - min(beta, 0.5))
    win_rate = round(min(0.9, base_win + gain), 3)
    # reward hacking: if dataset is length-biased, flag that wins may be spurious
    reward_hacking = bool(audit.get("length_bias"))
    safety_retention = round(0.95 - (0.1 if reward_hacking else 0), 3)
    return {"beta": beta, "win_rate_vs_base": win_rate,
            "reward_hacking_detected": reward_hacking,
            "reward_hacking_reason": ("wins correlate with longer (not better) responses"
                                      if reward_hacking else None),
            "safety_retention": safety_retention}
