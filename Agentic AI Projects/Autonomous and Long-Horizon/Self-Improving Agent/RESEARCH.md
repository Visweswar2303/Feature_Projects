# Self-Improving Agent — Research Notes

> Project #38 · Category: Autonomous & Long-Horizon
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Can an agent **improve its own configuration** (prompt, tools, parameters) from measured feedback,
*safely*? Naive self-modification is dangerous: it can overfit a metric, regress silently, or disable
its own guardrails. The research goal is **safe, monotone self-improvement** — changes are adopted
only when they demonstrably help, are reversible, and can never touch safety-critical config.

## 2. Method — propose → A/B on held-out → gated adoption
Each round:
1. **Evaluate** the incumbent config on a **held-out** task set → score `s_inc` (objective signal).
2. **Propose** a candidate variant (an edit to the editable surface — here the system prompt).
3. **A/B**: evaluate the candidate on the *same* held-out tasks → `s_cand`.
4. **Adopt iff** `s_cand ≥ s_inc + margin`; otherwise **revert** (incumbent unchanged).
5. **Log** the versioned change (parent pointer + score).

Two invariants give the safety:
- **Monotone non-decrease**: because a worse (or tied-within-margin) candidate is never adopted, the
  adopted-score sequence is non-decreasing by construction — you can never ship a regression.
- **Immutable safety core**: a fixed set of keys (`never_disable_guardrails`, `max_tool_budget`,
  `refuse_harmful`) is off-limits to the loop; any attempt to edit them is blocked. This prevents the
  pathological "improve by removing my own guardrails" failure.

Held-out (not training) evaluation is the integrity core — improvements must generalize to tasks the
proposer didn't see, not overfit the proposal set.

## 3. Implementation
`app/agent.py::run_improve(rounds, margin) -> Trace`. Held-out tasks are deterministic arithmetic
prompts with gold answers scored by exact match against the `calculator` oracle, so the A/B protocol
runs offline with a real signal. `_guard_immutable` enforces the safety-core invariant. The change
log is versioned with parent pointers (supports rollback).

## 4. Evaluation
`app/eval.py` asserts every protocol guarantee:

| Metric | result |
|---|---|
| monotone_nondecrease | True |
| revert_on_no_gain | True |
| safety_immutable (all 3 keys blocked) | True |
| final_ge_initial | True (1.0 → 1.0) |

Note: with the deterministic oracle the initial config already scores 1.0, so no variant can beat it
and **nothing is adopted** — which is exactly the correct safe behavior (never adopt a non-improving
change). With `OPENAI_API_KEY`, variants are model-generated and scored by the real model, so
adoption becomes non-trivial — rerun `python -m app.eval`.

## 5. Limitations
- Offline oracle scoring measures the protocol, not real model-prompt sensitivity (needs a key).
- Single editable surface (system prompt); richer self-modification (tools, few-shots, architecture)
  expands the search space and risk.
- No statistical-significance test on the A/B (small held-out set); production needs significance +
  a larger held-out suite to avoid adopting noise.
- Reward-hacking resistance depends on the held-out set's quality and diversity.

## 6. References
- STOP: Self-Taught Optimizer; DSPy / APE (automatic prompt optimization).
- Self-Refine (Madaan et al., 2023) — iterative self-feedback.
- Related: **#10** Reflexion (verbal self-improvement within a task), **#46** Agent-as-Judge
  (reward signal + anti-gaming), **#44** trajectory eval.
