# Plan-and-Execute Agent — Research Notes

> Project #08 · Category: Planning & Reasoning
> Companion to `README.md` (design spec), `app/agent.py` (implementation), `app/eval.py` (harness).

## 1. Problem statement

Step-at-a-time reactive agents (e.g. ReAct, #01) choose each action greedily and can lose the thread
on long-horizon tasks. **Plan-and-Execute** asks: does committing to an explicit multi-step plan up
front — then executing and *replanning on failure* — improve long-horizon coherence and give an
auditable, pre-approvable intent?

## 2. Method

Two policies over a task `g`:

- **Planner** `P(g) → [s_1, …, s_n]`, a dependency-ordered plan (a DAG; here a mostly-linear plan
  with optional backward dependencies `depends_on`).
- **Executor** `E(s_i, R_{<i}) → r_i`, which runs step `s_i` given prior results `R_{<i}` using real
  tools (a bounded tool-calling sub-loop).
- **Replanner** `P'(g, R, s_fail) → tail`, invoked when a step fails: it regenerates only the
  *remaining* steps, preserving completed work `R`.

The loop:
```
plan ← P(g);  validate(plan)
for each ready step s_i (deps satisfied), while budget:
    r_i ← E(s_i, R_{<i})
    if failed(r_i) and replans < K:  plan ← plan[:i+1] + P'(…);  replans++
answer ← summarize(g, R)
```

### 2.1 Plan representation & validation
Steps carry `depends_on`. `validate_plan` rejects (a) dependencies on missing steps and (b)
forward/self dependencies (cycle risk) — a plan failing validation falls back to a safe single step.
This is the "plan-validation guard" from the README's Guardrails Internals.

### 2.2 Replanning (the core mechanism)
On a terminal step error, completed steps are immutable; the replanner rewrites only the tail and
the loop continues from after the failed step. Bounded by `max_replans` to prevent plan thrashing.

## 3. Implementation

`app/agent.py`:
- `run_plan_execute(task, max_steps, max_replans) -> Trace` — the full loop.
- `parse_plan` (numbered-line → `PlanStep` DAG), `validate_plan` (cycle/dep check).
- Per-step execution via `run_tool_loop` over real tools (`calculator`, `web_search`, `web_fetch`,
  `run_python`); mock mode drives the real `calculator` deterministically so executability is
  measurable offline.
- Structured `Trace` (plan + per-step events + replan events + stop reason).

## 4. Evaluation

`app/eval.py` reports:

| Metric | Definition |
|---|---|
| `plan_validity_rate` | fraction of plans passing `validate_plan` |
| `executability` | plan steps completed without terminal error / total |
| `replan_recovery` | runs that recovered an answer after a failed step |
| `avg_plan_len`, `avg_steps_executed`, `avg_replans` | efficiency profile |

**Baselines / ablations**: (a) ReAct (#01) reactive baseline; (b) *no-replan* (set `max_replans=0`)
to isolate replanning's contribution; (c) *no-validation* to measure how often invalid plans occur.

## 5. Results (fill in with a key)

| Mode | plan_validity | executability | replan_recovery | avg_plan_len |
|---|---|---|---|---|
| mock | 1.0 | ~1.0 (calculator) | 1.0 | 1.0 (fallback) |
| real | run `python -m app.eval` | | | |

Mock exercises the mechanics (single-step plan + real calculator); real measures planner quality.

## 6. Limitations
- Up-front plans can be wrong for tasks needing mid-course discovery (ReAct interleaving can adapt
  faster); mitigated but not eliminated by replanning.
- Linear-plus-back-deps plan model, not a full parallel DAG scheduler.
- Failure detection is heuristic (terminal "error" with no tool steps).

## 7. References
- Wang et al. *Plan-and-Solve Prompting.* ACL 2023.
- Kim et al. *LLMCompiler.* 2023 (parallel plan execution).
- Yao et al. *ReAct.* 2022 (reactive baseline, project #01).
- Related: **#09** Tree-of-Thoughts (search over plans), **#12** Hierarchical Decomposer,
  **#13** Goal-Conditioned, **#39** HITL (pre-execution plan approval).
