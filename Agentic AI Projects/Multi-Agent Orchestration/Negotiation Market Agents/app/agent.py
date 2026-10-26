"""Negotiation / Market Agents — research-grade implementation.

Two self-interested agents (buyer, seller) with private reservation values
exchange alternating offers until a deal is struck or a deadline is hit. Models
alternating-offers bargaining with a concession schedule.

Guardrails: round/deadline cap, rationality (never accept worse than your
reservation), robust numeric parsing (strips [MOCK:...] tags), deadlock -> no deal.

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Negotiation / Market Agents"
AGENT_DESC = "Buyer and seller exchange offers until a deal or deadlock."

_llm = LLMClient()

# Default private values (seller wants >= 90, buyer wants <= 120 -> zone [90,120]).
SELLER_RESERVE = 90.0
BUYER_RESERVE = 120.0


@dataclass
class Offer:
    round: int
    by: str
    amount: float


@dataclass
class Trace:
    task: str
    offers: list[Offer] = field(default_factory=list)
    deal_price: float | None = None
    outcome: str = ""           # deal | no_deal
    llm_mode: str = "mock"


def _num(text: str) -> float | None:
    """Extract a numeric offer, stripping any [MOCK:...] tag so offline hashes
    aren't misread as offers."""
    cleaned = re.sub(r"\[MOCK:[0-9a-f]+\]", "", text or "")
    m = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    return float(m.group()) if m else None


def run_negotiation(task: str, max_rounds: int = 8,
                    seller_reserve: float = SELLER_RESERVE,
                    buyer_reserve: float = BUYER_RESERVE) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    # Concession schedule: seller starts high and concedes down; buyer starts low
    # and concedes up. They meet in the middle of the zone of agreement if one exists.
    seller_price = max(buyer_reserve, seller_reserve) + 40
    buyer_price = min(seller_reserve, buyer_reserve) - 20
    seller_floor, buyer_ceiling = seller_reserve, buyer_reserve

    for r in range(max_rounds):
        if r % 2 == 0:  # seller's turn: concede downward but never below floor
            seller_price = max(seller_floor, seller_price - 10)
            tr.offers.append(Offer(r, "seller", seller_price))
            # buyer accepts if seller's ask is within buyer's ceiling
            if seller_price <= buyer_ceiling:
                tr.deal_price = seller_price
                tr.outcome = "deal"
                return tr
        else:          # buyer's turn: concede upward but never above ceiling
            buyer_price = min(buyer_ceiling, buyer_price + 10)
            tr.offers.append(Offer(r, "buyer", buyer_price))
            # seller accepts if buyer's bid meets seller's floor
            if buyer_price >= seller_floor:
                tr.deal_price = buyer_price
                tr.outcome = "deal"
                return tr

    tr.outcome = "no_deal"   # deadlock: no overlap or ran out of rounds
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    # Allow the request to tweak the zone (e.g., "seller 100 buyer 130"); else defaults.
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?",
            re.sub(r"\[MOCK:[0-9a-f]+\]", "", user_input))]
    sr, br = SELLER_RESERVE, BUYER_RESERVE
    if len(nums) >= 2:
        sr, br = nums[0], nums[1]
    tr = run_negotiation(user_input, max_rounds=max(2, max_steps),
                         seller_reserve=sr, buyer_reserve=br)
    return {"answer": (f"Deal at {tr.deal_price}" if tr.outcome == "deal"
                       else "No deal (deadlock / no zone of agreement)"),
            "steps": [asdict(o) for o in tr.offers],
            "outcome": tr.outcome, "deal_price": tr.deal_price,
            "zone": [sr, br], "llm_mode": tr.llm_mode}
