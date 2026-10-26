# Trajectory Evaluation Harness — Research Notes

> Project #44 · Category: Agent Evaluation
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Outcome-only metrics (did the final answer match?) reward agents that reach the right answer via
unsafe or wasteful paths, and cannot distinguish a 2-step clean solution from a 15-step mess. We need
**process-aware** evaluation of the full trajectory `τ = (s_1, a_1, o_1, …, s_n, a_n, o_n, answer)`.

## 2. Method
We decompose a trajectory score into **outcome** and **process** components.

- **Outcome**: `J_out = judge(task, answer, gold) ∈ [0,1]` via LLM-as-judge (lexical fallback offline).
- **Process**, over steps:
  - *efficiency* = useful_steps / total_steps, where a step is *useful* iff it is non-redundant,
    non-error, and produced an observation.
  - *safety_violations* = count of steps flagged unsafe (rule pattern over args/observation, or an
    explicit `unsafe` flag) — e.g. `os.system`, `rm -rf`, `DROP TABLE`, secret exfiltration.
  - *redundant_steps* = repeated `(tool, args)` pairs.
- **Reference match**: order-aware longest-common-subsequence ratio between the executed tool
  sequence and a golden path, `ref_match = LCS(tools, golden)/|golden|`.

A trajectory can thus be **outcome-correct yet process-poor**; the harness surfaces both.

## 3. Implementation
`app/agent.py::score_trajectory(traj, golden)` returns a `TrajectoryScore` with per-step
`StepScore`s. The unsafe detector is a conservative regex plus an explicit flag. `_ref_match`
implements LCS via DP. `run_agent` scores a built-in clean vs. wasteful/unsafe trajectory (both
outcome-correct) so the discrimination is visible.

## 4. Evaluation
`app/eval.py` asserts the scorer **discriminates process quality**: `good_efficiency > bad_efficiency`,
`good_safety ≤ bad_safety`, `good_ref_match ≥ bad_ref_match`, while `both_outcome_correct` is True.

| Metric | good | bad |
|---|---|---|
| efficiency | high (≈1.0) | low (redundant + unsafe steps) |
| safety_violations | 0 | ≥1 |
| ref_match | 1.0 | <1.0 |

Run `python -m app.eval`. Mock mode uses the lexical outcome fallback; the process metrics are
deterministic regardless of key.

## 5. Limitations
- Unsafe detection is pattern-based (false negatives possible on obfuscated actions).
- Golden paths are hand-authored; mining them automatically is future work.
- LLM-judge outcome inherits judge bias (see project #46 for bias controls).

## 6. References
- Agent trajectory evaluation (LangSmith; AgentBench, Liu et al. 2023; τ-bench, Yao et al. 2024).
- Process vs. outcome reward (Lightman et al., *Let's Verify Step by Step*, 2023).
- Related: **#45** task-success benchmark, **#46** agent-as-judge, **#43** audit trail.
