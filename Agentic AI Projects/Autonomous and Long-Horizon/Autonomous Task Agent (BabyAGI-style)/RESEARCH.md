# Autonomous Task Agent (BabyAGI-style) — Research Notes

> Project #34 · Category: Autonomous & Long-Horizon
> Companion to `README.md` (design spec), `app/agent.py` (implementation), `app/eval.py` (harness).

## 1. Problem statement
Given a high-level **objective** (not a single task), drive progress autonomously: decide what to do
next, do it, and use the outcome to decide the following step — without a human issuing each
instruction. The research challenge is **bounded, goal-anchored autonomy**: open-ended self-direction
that does not explode into unrelated work, loop forever, or burn unbounded budget.

## 2. Method — task-driven autonomous loop
Following Nakajima's BabyAGI formulation, the agent is a loop over a **prioritized task queue** `Q`:

1. **Seed**: an LLM planner proposes initial tasks from the objective `O`.
2. **Execute**: pop the highest-priority task `τ`; run it (here via a real tool loop, so `τ` may call
   web/python/calculator); record the result `r`.
3. **Create**: an LLM proposes follow-up tasks from `(O, τ, r)`.
4. **Prioritize**: re-score and re-sort `Q`.
5. Repeat until a budget or completion criterion halts the loop.

### 2.1 Objective anchoring (the key safety mechanism)
Each candidate task `d` gets a relevance score to the objective,
`rel(d, O) = |tok(d) ∩ tok(O)| / |tok(d) ∪ tok(O)|` (Jaccard over word tokens — an embedding-free
proxy; swap in cosine similarity of embeddings for production). Tasks with `rel < θ` (after the seed
phase) are **pruned** as drift. This is what prevents the classic autonomous-agent failure of
wandering into tangential work.

### 2.2 Budgets & dedup
Hard caps on **created tasks** (`max_tasks`) and **executed steps** (`max_steps`), plus a `seen`-set
dedup guard, bound cost and prevent task explosion / re-queuing completed work. Completion is a
summary+criteria check, not merely an empty queue.

## 3. Implementation
`app/agent.py::run_autonomous(objective, max_tasks, max_steps, anchor_threshold) -> Trace`.
A structured `Trace` records every executed task, its result, created/pruned counts, and the stop
reason. `_execute` uses `run_tool_loop` with real tools; all LLM parsing is defensive so mock-mode
(unstructured) output degrades to sensible fallbacks instead of looping.

## 4. Evaluation
`app/eval.py` reports `objective_progress`, `task_explosion_ok` (budget honored), `dedup_ok`,
`avg_executed`, and `total_pruned_offgoal` over a fixed objective set.

| Metric | mock (offline) |
|---|---|
| objective_progress | 1.0 |
| task_explosion_ok | 1.0 |
| dedup_ok | 1.0 |
| avg_executed | 2.0 |

Mock numbers verify loop/budget mechanics only (the summary is scripted). With `OPENAI_API_KEY` the
task text is model-generated — rerun `python -m app.eval` to measure real behavior, and inject an
off-objective seed to observe the drift guard raise `total_pruned_offgoal`.

## 5. Limitations
- Jaccard relevance is a coarse anchor; embeddings would be stronger.
- No persistence across runs (the queue is in-memory); pair with checkpointing (#49) for long horizons.
- Mock mode cannot exhibit genuine task diversity, so drift-pruning is only observable with a key.

## 6. References
- Nakajima, Y. *Task-driven Autonomous Agent (BabyAGI).* 2023.
- Significant-Gravitas. *Auto-GPT.* 2023.
- Related: **#13** Goal-Conditioned Planning (success criteria), **#08** Plan-and-Execute,
  **#49** Checkpointing (durable long-horizon), **#39** HITL (gating real side-effects).
