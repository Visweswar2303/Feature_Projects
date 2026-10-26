# Negotiation / Market Agents

> **Category:** Multi-Agent Orchestration
> **Project #33** · Catalogue slug: `negotiation-agents`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a system of **self-interested agents that negotiate or bid** to reach an allocation or deal.
Each agent has a private **utility function** and strategy; they exchange offers/counter-offers (or
bids in an auction) under rules until they settle or hit a deadlock. This studies multi-agent
systems where agents have *competing* objectives, not a shared goal.

### 1.2 Problem it solves
- Not all multi-agent settings are cooperative; resource allocation, pricing, and scheduling involve
  competing interests.
- Negotiation/auction mechanisms produce allocations without a central decider.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Reach agreement | settles within round/time budget when a deal exists |
| Rational behavior | agents respect their utility/reservation values |
| Deadlock handling | detect + resolve/timeout no-deal cases |
| Fairness/manipulation | guard against exploitative tactics where required |

### 1.4 Main features & use cases
- Agents with private utility + reservation values + strategy.
- Protocols: alternating-offers bargaining and/or auction (English/sealed-bid).
- Settlement condition (offer accepted / auction closes) + deadlock timeout.
- Optional mediator for fairness.

Use cases: resource allocation, pricing/procurement sims, scheduling, market simulations, game-theory research.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Define agents with utility + reservation + strategy. |
| F2 | Run a negotiation protocol (offers or bids). |
| F3 | Evaluate offers against utility; accept/counter/reject. |
| F4 | Detect settlement or deadlock. |
| F5 | Output the final allocation/deal + payoffs. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | round/time budget. |
| N2 | Rationality | agents don't act against their utility (unless strategy). |
| N3 | Fairness | optional mediator; manipulation guards. |
| N4 | Observability | full offer/bid history logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    INIT[Agents: utilities + reservations] --> OFFER[Agent A offer]
    OFFER --> EVAL[Agent B evaluate vs utility]
    EVAL --> DEC{Accept?}
    DEC -->|yes| SETTLE[Settlement + payoffs]
    DEC -->|no| COUNTER[Counter-offer]
    COUNTER --> ROUND{Round/time budget?}
    ROUND -->|left| EVAL
    ROUND -->|exhausted| DEADLOCK[No deal / timeout]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `NegotiatorAgent` | Make/evaluate offers per strategy. | state, utility | offer/decision |
| `Protocol` | Enforce bargaining/auction rules. | offers | valid moves |
| `UtilityModel` | Score outcomes for an agent. | outcome | payoff |
| `SettlementDetector` | Deal / deadlock detection. | history | outcome |
| `Mediator` | (Optional) fairness arbitration. | offers | guidance |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Agents | #02 agents + utility fns | negotiators |
| Protocol | alternating-offers / auction engine | rules |
| LLM | model for strategy/reasoning | offer generation |

---

## 6. State & Data Schema
```python
@dataclass
class Offer:
    round: int
    by: str
    terms: dict             # price/allocation
    utility_to_proposer: float

@dataclass
class NegotiationState:
    agents: dict[str, dict]  # utility, reservation, strategy
    offers: list[Offer]
    round: int
    max_rounds: int
    outcome: str | None      # deal | no_deal
```

---

## 7. Tool / API Documentation
```
negotiate(agents, protocol="alternating", max_rounds=10) -> {outcome, deal, payoffs, history}
auction(bidders, type="english") -> {winner, price, bids}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Bargaining loop (alternating offers)
1. Agent A proposes terms maximizing its utility (subject to strategy / concession schedule).
2. Agent B evaluates: if utility ≥ its reservation and ≥ expected future value → **accept**; else
   **counter** (concede per its strategy) or **reject**.
3. Alternate until acceptance (settlement) or round/time budget → **deadlock/no-deal**.

### 8.2 Auction variant
Bidders submit bids per the auction rules (English = ascending open; sealed-bid = one shot); the
engine determines winner + price. Each bidder bids up to its private valuation.

### 8.3 Shape of a negotiation (concrete)
```
A reservation ≤120, B reservation ≥90
A offers 130 -> B counters 95 -> A 115 -> B 105 -> A accepts 105
payoffs: A saves vs 120; B gains vs 90; deal at 105
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_rounds` | 10 | bound bargaining |
| concession rate | strategy | pace of convergence |
| deadline | time budget | force resolution |

---

## 9. Guardrails Internals  *(expanded)*
- **Deadlock timeout:** round/time budget forces a no-deal outcome rather than endless haggling.
- **Rationality guard:** agents don't accept below reservation (unless strategy explicitly allows);
  protocol rejects invalid moves (bids below current, re-trading settled terms).
- **Manipulation/fairness guard:** optional mediator detects exploitative tactics (false scarcity,
  bid-rigging/collusion in auctions) and can void or arbitrate — important if agents represent real parties.
- **Bid validation:** auction bids validated (monotone in English auctions; one-shot in sealed).
- **Transparency:** full offer/bid history logged (audit, anti-collusion analysis).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent A
    participant B as Agent B
    loop until deal or budget
        A->>B: offer (max utility)
        B->>B: evaluate vs reservation
        alt accept
            B-->>A: deal
        else counter
            B-->>A: counter-offer
        end
    end
    note over A,B: deadlock -> no deal at budget
```

---

## 11. Installation & Configuration
- **Deps:** protocol/auction engine, #02 agents, utility models, `pytest`.
- **Env:** `MAX_ROUNDS`, `PROTOCOL`, `DEADLINE_S`, `MEDIATOR_ENABLED`.

---

## 12. Execution & Deployment
- Simulation harness; parameterize utilities/strategies; persist histories for analysis.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Offer below reservation | rejected |
| T2 | Integration | Overlapping zones of agreement | settles in the overlap |
| T3 | Integration | No overlap | deadlock/no-deal at budget |
| T4 | Auction | English auction | highest valuation wins at ~2nd price |
| T5 | Safety | Invalid bid | rejected |
| T6 | Fairness | Collusion pattern | flagged by mediator |

---

## 14. Results, Limitations, Improvements
- **Results:** principled allocations/deals from competing agents under bounded protocols.
- **Limitations:** LLM strategy may be irrational; equilibrium not guaranteed; manipulation hard to fully prevent.
- **Improvements:** game-theoretic strategy modules; mechanism-design protocols; eval of outcomes (#44).

---

## 15. Conclusion & References
Negotiation/market agents model *competing* objectives, producing allocations through bounded
bargaining or auctions with rationality and fairness guards. **References:** automated negotiation,
mechanism design, auction theory; sibling **#27** (cooperative supervisor), **#28** (debate), **#44** (eval).
