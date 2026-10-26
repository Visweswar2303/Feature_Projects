# Negotiation / Market Agents — Research Notes

> Project #33 · Category: Multi-Agent Orchestration

## 1. Problem statement
Not all multi-agent settings are cooperative. When agents have **competing** objectives (a buyer and
a seller), can a bounded bargaining protocol reach a rational allocation — and correctly fail when no
deal is possible?

## 2. Method — alternating-offers bargaining
Two agents with private **reservation values**: seller floor `s` (won't sell below), buyer ceiling
`b` (won't pay above). The **zone of agreement** exists iff `s ≤ b`. Agents alternate offers under a
monotone **concession schedule**: the seller starts high and concedes down toward `s`; the buyer
starts low and concedes up toward `b`. An offer is accepted when it crosses the other party's
reservation. If the rounds run out or `s > b`, the outcome is **no deal** (deadlock).

This is the discrete alternating-offers model (Rubinstein-style), simplified to a fixed concession
rate; with `s ≤ b` it settles inside `[s, b]`.

### 2.1 Guardrails
- **Rationality**: no agent accepts a price worse than its reservation (verified in eval).
- **Deadline/round cap**: bounded bargaining → forced `no_deal` rather than endless haggling.
- **Robust numeric parsing** (`_num`): strips `[MOCK:...]` tags so offline hash digits are never
  misread as offers.

## 3. Implementation
`app/agent.py`: `run_negotiation(task, max_rounds, seller_reserve, buyer_reserve) -> Trace`. The
protocol is deterministic (a bargaining mechanism), so outcomes do not depend on LLM mode; the
request may encode a custom zone (`"seller 100 buyer 130"`).

## 4. Evaluation
`app/eval.py`: `correct_outcome_rate` (deal iff a zone exists), `zone_rate` (deal lands inside
`[s,b]`), `rationality_rate`, over overlap and no-overlap cases.

| Case | zone | expected | result |
|---|---|---|---|
| [90,120] | yes | deal in zone | run `python -m app.eval` |
| [50,200] | yes | deal in zone | |
| seller 150 > buyer 100 | no | no_deal | |

## 5. Limitations
- Fixed concession rate (not a learned/strategic policy); no incomplete-information Bayesian updating.
- Two parties only; auctions/multi-party mechanisms are future work.

## 6. References
- Rubinstein. *Perfect Equilibrium in a Bargaining Model* (1982).
- Automated-negotiation / mechanism-design literature.
- Related: **#27** cooperative supervisor (contrast), **#28** debate.
