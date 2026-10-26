# Goal-Conditioned Planning Agent — Research Notes

> Project #13 · Category: Planning & Reasoning
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Two classic agent failures: **premature stopping** (declaring success before the task is actually
done) and **goal drift** (wandering off the original objective over many steps). This project makes
the goal operational: an explicit set of **checkable success criteria** that gate completion.

## 2. Method — criteria-gated acting

Represent a goal `g` as a set of verifiable criteria `C = {c_1, …, c_m}`, each with a predicate
`check(c, state) → bool`. The loop:
```
C ← DeriveCriteria(g)
while ∃ unmet c and budget:
    produced ← Act(g, first_unmet(C), state)
    state ← state ⊕ produced
    if produced advances no unmet criterion: drift_events++        # drift detection
    for c in C: if check(c, state): c.met ← True                   # objective gate
done ← all(c.met for c in C)                                        # completion gate
```

Completion is a function of **validated criteria**, never the model saying "done" — the
premature-completion guard. Drift is detected when a step advances no unmet criterion.

### 2.1 Verifiable predicates
`check` supports `contains` / `equals` / `numeric` targets, so completion is objective offline. With
a key, `DeriveCriteria` is the LLM (criteria then parsed into predicates); offline, numbers in the
goal become concrete targets that must appear in the answer.

## 3. Implementation
- `run_goal_conditioned(goal, max_steps) -> Trace`; `Criterion(text, kind, target, met)`.
- Act → accumulate state → re-check all criteria → drift accounting; stop only when all met or budget.
- Reports `completed`, `premature_blocked` (unmet criteria at stop), `drift_events`.

## 4. Evaluation

`app/eval.py` on multi-criteria goals:

| Metric | Definition |
|---|---|
| `completion_accuracy` | met all criteria and stopped for the right reason |
| `premature_stop_rate` | stopped "done" with criteria unmet (should be ≈ 0 — the guard) |
| `criteria_met_rate` | mean fraction of criteria satisfied |
| `avg_drift_events` | mean steps that advanced nothing |

Because criteria are verifiable, `premature_stop_rate ≈ 0` is a hard check that the completion gate
works. (Offline the deterministic schedule satisfies one criterion per step, so completion is
reached within budget and never falsely before.)

## 5. Results

| Mode | completion_acc | premature_stop_rate | criteria_met_rate |
|---|---|---|---|
| mock (verifiable criteria) | run `python -m app.eval` | ~0 | high |
| real (your key) | | | |

## 6. Limitations
- Only as good as the derived criteria — vague/unverifiable criteria weaken the gate.
- Substring/numeric predicates are simple; rich criteria need stronger validators (judge #46).
- Progress estimation is coarse (advance/no-advance), not a learned distance-to-goal.

## 7. References
- Goal-conditioned RL / agents literature (criteria as reward surrogates).
- Rubric-grounded evaluation (ties to project #46).
- Related: **#08** Plan-and-Execute, **#34** Autonomous Task Agent (uses criteria to stop),
  **#46** agent-as-judge (criteria validation).
