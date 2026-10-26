# Semantic-Memory Agent — Research Notes

> Project #15 · Category: Memory & State
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Episodic memory (#14) stores *events*; many uses need distilled, durable *knowledge* that stays
**consistent** over time. Research question: how do we extract atomic facts from interactions and
keep them contradiction-free as new, conflicting information arrives?

## 2. Method — versioned S/P/O facts with belief revision
Each utterance is distilled into atomic triples `f = (subject, predicate, object)` with a confidence.
Facts form a small knowledge base with **truth maintenance**:

- **Extraction**: LLM emits `[subject, predicate, object]` triples (mock mode uses a regex heuristic
  for common patterns — "I like X", "I'm allergic to X", "my X is Y" — so it runs offline).
- **Normalization**: subject/predicate lowercased + whitespace-collapsed for matching.
- **Conflict resolution (belief revision)**: when a new fact shares `(subject, predicate)` with an
  active fact but a different object, the new one **supersedes** the old. The old row is *not deleted*;
  its `superseded_by` is set to the new row's id. This preserves **provenance and history** — a core
  requirement for auditable memory.
- **Recall**: active facts (`superseded_by IS NULL`) ranked by lexical overlap with the query.

Invariant maintained: *no two active facts share `(subject, predicate)` with different objects.*

## 3. Implementation
- **Real persistence**: `facts` table in SQLite via `app/tools.py::sqlite_query` (versioned rows).
- `extract_facts` → LLM (or heuristic) triples; `store_fact` → dedup / add / supersede with versioning;
  `recall_facts` → relevant active facts.
- Conflict logic and storage are **deterministic and key-independent**; the LLM only raises
  extraction quality.

## 4. Evaluation (`app/eval.py`)
A scripted dialogue introduces a contradiction (`diet=vegetarian` → `diet=vegan`) and checks:

| Metric | Meaning |
|---|---|
| `supersession_ok` | the contradictory fact superseded the old; only `vegan` is active |
| `no_active_contradiction` | invariant holds over all active facts |
| `provenance_kept` | the old `vegetarian` row still exists (history preserved) |

Deterministic + key-independent — valid without an API key.

## 5. Results

| Mode | supersession_ok | no_active_contradiction | provenance_kept |
|---|---|---|---|
| offline | _run `python -m app.eval`_ | | |

## 6. Limitations
- Lexical recall + normalization miss synonymy/coreference ("mum" vs "mother"); an entity resolver or
  embeddings would help.
- Conflict policy is "newer wins"; real systems weigh confidence/source and may flag for review.
- Extraction heuristic covers common patterns only; the LLM path generalizes.
- No temporal validity intervals (facts true only within a time range) — a known KB extension.

## 7. References
- Truth maintenance systems / belief revision (AGM).
- Knowledge-base construction from text (open information extraction).
- Related: **#14** Episodic (events), **#18** Consolidation (episodes → facts), **#19** Shared-Memory.
