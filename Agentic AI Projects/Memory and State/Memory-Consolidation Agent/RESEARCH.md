# Memory-Consolidation Agent — Research Notes

> Project #18 · Category: Memory & State
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Raw memory (episodes, #14) grows unbounded and noisy: duplicates, stale items, redundant events.
Research question: can a background "sleep" process **compact** the store — merging duplicates,
distilling recurring patterns into facts, decaying/pruning stale items — **without losing recall**
of what still matters?

## 2. Method — cluster → summarize → distill → decay → prune (with a rollback gate)
1. **Snapshot** the store (for rollback).
2. **Cluster** related episodes: build a similarity graph (Jaccard overlap ≥ `SIM_THRESHOLD`) and take
   connected components (union-find).
3. **Summarize** each multi-member cluster into one compact episode (LLM, or dedup-join offline).
4. **Distill** recurring clusters into semantic facts.
5. **Decay** salience by age: `sal · exp(-ln2 · age_days / H)`, `H = 14d`; **prune** below
   `SALIENCE_FLOOR`.
6. **Recall-regression gate**: measure recall of probe topics before/after; if recall dropped,
   **roll back** to the snapshot. This enforces "compaction must not cost recall."

This operationalizes the generative-agents reflection idea plus a forgetting curve, with a safety
gate that most informal "summarize my memory" approaches lack.

## 3. Implementation
- **Real persistence**: `cepisodes` + `cfacts` tables in SQLite via `app/tools.py`.
- Clustering (union-find over Jaccard), decay, prune, and the rollback gate are **deterministic and
  key-independent**; the LLM only polishes cluster summaries.
- `consolidate(probes)` returns before/after counts, distilled-fact count, recall before/after, and
  whether it rolled back.

## 4. Evaluation (`app/eval.py`)
Seeds near-duplicate episodes across topics (weather ×3, jazz ×2, dentist ×1):

| Metric | Meaning |
|---|---|
| `compaction_ratio` | `1 − n_after/n_before` (store shrinkage) |
| `recall_preserved` | recall of probe topics not reduced by consolidation |
| `distilled_facts` | recurring clusters turned into facts |
| `rolled_back` | whether the regression gate fired |

Deterministic + key-independent.

## 5. Results

| Mode | n_before→n_after | compaction | recall_preserved | facts |
|---|---|---|---|---|
| offline | _run `python -m app.eval`_ | | | |

## 6. Limitations
- Lexical clustering misses semantic duplicates that embeddings would merge.
- The recall proxy is keyword presence; a real system would use held-out query sets with graded relevance.
- Fixed half-life / threshold; adaptive decay would respect access frequency (reinforcement on recall).
- Consolidation is batch; an online incremental variant would avoid snapshot cost.

## 7. References
- Park et al. *Generative Agents* (reflection / memory synthesis), 2023.
- Forgetting-curve / spaced-decay memory models (Ebbinghaus; ACT-R base-level activation).
- Related: **#14** Episodic (source store), **#15** Semantic (distilled facts), **#17** Working-Memory.
