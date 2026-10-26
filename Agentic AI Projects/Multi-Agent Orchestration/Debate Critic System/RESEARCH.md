# Debate / Critic System — Research Notes

> Project #28 · Category: Multi-Agent Orchestration

## 1. Problem statement
A single agent is overconfident and misses its own errors. Does structured disagreement
(propose → critique → revise, adjudicated by a judge) improve factuality and reasoning over a
single-pass answer?

## 2. Method — multi-agent debate
Roles: Proposer `P`, Critic `C`, Judge `J`. Round loop:
1. `P` emits answer `a_0`.
2. For round `r = 1..R`: `C` produces objections `c_r` to `a_{r-1}`; if `c_r` is a concession or a
   repeat (no new objection), the debate **converges**; otherwise `P` revises to `a_r` addressing `c_r`.
3. `J` issues the final verdict from the last answer.

Debate is a variance-reduction / error-finding procedure: independent critique provides a signal the
proposer's own distribution does not, so errors that survive self-consistency can still be caught.

### 2.1 Guardrails
- **Round cap** `R` (default 3) — debate cannot run forever.
- **Convergence detection** — explicit `CONCEDE` or an unchanged critique ends the debate early.
- **Critic-grounding** — empty/trivial critiques are rejected (`_nonempty_critique`) so a hollow
  "I disagree" cannot masquerade as a round of work.
- **Judge impartiality note** — the judge prompt asks for indifference to verbosity/order (bias
  controls are developed fully in project #46).

## 3. Implementation
`app/agent.py`: `run_debate(task, max_rounds) -> Trace` with a typed turn log (role, round, content).
Mock mode yields deterministic debate text (no genuine disagreement) so the control flow is
observable offline; a key enables real critique/revision.

## 4. Evaluation
`app/eval.py`: `verdict_rate`, `convergence_rate`, `avg_rounds`, `critic_engaged_rate` over a fixed
task set.

| Mode | verdict_rate | convergence_rate | avg_rounds |
|---|---|---|---|
| mock | run `python -m app.eval` | | |
| real | (your key) | | |

**Baseline**: single-pass Proposer answer (no critic). With a key, measure correction rate on items
the single pass gets wrong.

## 5. Limitations
- Cost scales with rounds × agents.
- Judge quality bounds results; personas from the same model can entrench rather than diverge.
- Mock mode shows mechanics only.

## 6. References
- Du et al. *Improving Factuality and Reasoning via Multiagent Debate* (2023).
- Madaan et al. *Self-Refine* (2023).
- Related: **#46** agent-as-judge (bias controls), **#27** supervisor, **#10** reflexion.
