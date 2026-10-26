# Procedural-Memory Agent — Research Notes

> Project #16 · Category: Memory & State
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Agents re-derive the same multi-step procedure every time they meet a recurring task — wasting
tokens and risking variance. Research question: can an agent *learn a reusable skill* from a
successful run and *replay* it on similar future tasks, accumulating competence?

## 2. Method — a skill library (case-based reasoning)
A **skill** is a generalized, parameterized procedure `(name, signature, steps)` distilled from a
successful trajectory. The loop:

1. **Match**: for a new task, compute the lexical **signature overlap** (Jaccard over content tokens)
   against stored skills; take the best if it clears `MATCH_FLOOR`.
2. **Validate + replay**: if matched, replay the stored steps (and bump `success`).
3. **Learn**: if no match, solve fresh (real tools where possible), then store the trajectory as a
   new skill.
4. **Deprecate**: a skill whose `fail` count crosses `DEPRECATE_AFTER` is retired (`deprecated=1`).

This mirrors Voyager's growing skill library (Wang et al., 2023) and classic case-based reasoning.

## 3. Implementation
- **Real persistence**: `skills` table in SQLite via `app/tools.py::sqlite_query`.
- `match_skill` is deterministic lexical-signature overlap (key-independent); `learn_skill` stores a
  JSON step list; fresh solve uses the real `calculator` for arithmetic tasks and the LLM otherwise.
- Matching + reuse accounting are verifiable without an API key.

## 4. Evaluation (`app/eval.py`)
| Metric | Meaning |
|---|---|
| `learns_on_first` | a novel task triggers fresh-solve + skill creation |
| `replays_on_repeat` | a near-identical later task replays the learned skill |
| `no_false_match` | an unrelated task does **not** replay an irrelevant skill |
| `reuse_rate` | fraction of repeat tasks served by replay |

Deterministic + key-independent.

## 5. Results

| Mode | learns_on_first | replays_on_repeat | no_false_match | reuse_rate |
|---|---|---|---|---|
| offline | _run `python -m app.eval`_ | | | |

## 6. Limitations
- Signature matching is lexical; paraphrased tasks may miss (embeddings would generalize).
- Parameterization is coarse (whole step strings), so replay is best for structurally-identical tasks.
- No precondition *checking* against live state beyond the match score (full version validates
  environment preconditions before replay).
- Over-general skills can misfire — the deprecate-on-failure guard is the safety valve.

## 7. References
- Wang, Xie, Jiang, et al. *Voyager: An Open-Ended Embodied Agent with LLMs.* 2023 (skill library).
- Case-based reasoning (Aamodt & Plaza, 1994).
- Related: **#10** Reflexion (lessons), **#14/#15** episodic/semantic memory, **#38** self-improving.
