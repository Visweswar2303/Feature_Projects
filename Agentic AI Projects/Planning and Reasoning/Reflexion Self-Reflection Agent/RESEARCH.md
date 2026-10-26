# Reflexion Self-Reflection Agent — Research Notes

> Project #10 · Category: Planning & Reasoning
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Agents repeat mistakes across attempts because nothing persists the lesson. **Reflexion** asks:
can an agent improve across trials *without weight updates*, purely by writing verbal lessons from
its failures and conditioning the next attempt on them?

## 2. Method — verbal reinforcement learning (Shinn et al., 2023)

Three components over a task `g`:
- **Actor** `π(a | g, M)` — produces an attempt, conditioned on reflection memory `M`.
- **Evaluator** `E(a) → (score, feedback)` — scores the attempt. Verifiable where possible
  (exact/substring match to a gold answer, or code execution), else an LLM judge.
- **Self-Reflection** `R(a, feedback) → lesson` — a short natural-language lesson appended to `M`.

Loop:
```
M ← ∅
for n in 1..K:
    a ← Actor(g, M)
    (score, fb) ← Evaluator(a)
    if score ≥ 1: return SOLVED
    M ← M ∪ { Reflection(a, fb) }
```
The improvement signal lives entirely in `M` — a growing list of terse lessons injected into the
Actor's context, i.e. reinforcement by words rather than gradients.

## 3. Implementation
- `run_reflexion(task, gold, max_trials) -> Trace`; `Trial` records (attempt, score, feedback,
  reflection).
- **Verifiable evaluator** `_evaluate`: exact/substring match against `gold` when provided (no model
  trust); LLM judge only for open-ended tasks.
- Reflection memory is the `reflections` list, injected into each subsequent Actor prompt.
- Mock mode uses a deterministic improving signal (score rises with the number of lessons held) so
  the **success-vs-trial** curve is demonstrable offline; with a key the lift comes from real
  reflections.

## 4. Evaluation

`app/eval.py` on 4 gold-answer tasks:

| Metric | Definition |
|---|---|
| `success_at_trial[k]` | cumulative fraction solved by trial k (should be non-decreasing) |
| `final_success_rate` | solved by the last trial |
| `avg_trials_to_solve` | mean trials among solved tasks |

The central validation is that `success_at_trial` is **monotone non-decreasing** in `k` — the
signature of Reflexion working. Gold answers make the evaluator verifiable, so the curve reflects
real solving, not judge noise.

## 5. Results

| Mode | success@1 | success@K | avg_trials |
|---|---|---|---|
| mock (deterministic lift) | low | rises to high | — |
| real (your key) | run `python -m app.eval` | | |

## 6. Limitations
- Entirely dependent on evaluator quality; a noisy evaluator yields bad reflections.
- Context growth with many lessons; terse reflections mitigate but don't eliminate this.
- Can oscillate if reflections conflict (an overcorrection guard / dedup is a documented extension).

## 7. References
- Shinn, Cassano, Gopinath, Narasimhan, Yao. *Reflexion: Language Agents with Verbal Reinforcement
  Learning.* NeurIPS 2023 / arXiv:2303.11366.
- Madaan et al. *Self-Refine.* 2023.
- Related: **#11** Self-Correction Code (execution feedback), **#16** Procedural Memory (persisting
  lessons as skills), **#46** agent-as-judge (evaluator).
