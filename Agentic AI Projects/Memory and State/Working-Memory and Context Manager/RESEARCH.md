# Working-Memory & Context Manager — Research Notes

> Project #17 · Category: Memory & State
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
The context window is finite. Naive agents overflow it or waste it on low-value content, and careless
truncation drops *load-bearing* facts. Research question: given a working set of candidate segments
and a token budget, what assembly policy keeps the context within budget **while never losing the
segments that matter**?

## 2. Method — priority assembly with pinning, compression, and paging
Model working memory as a set of typed **segments** with a priority order:

```
system > pinned > goal/plan > recent > recalled > scratchpad > raw tool output
```

Assembly (`assemble`) under budget `B`:
1. Sort by priority (pinned first).
2. Include segments as-is while they fit.
3. Under pressure, **compress** low-priority segments (~4:1 summary) if the summary fits.
4. Otherwise **page out** (evict to a recoverable store).
5. **Invariant**: pinned segments are *always* included — even if that pushes total tokens over `B`
   — because losing the goal or a key fact is worse than exceeding budget. Non-pinned content is held
   strictly within `B`.

Token count uses a whitespace proxy (deterministic, key-free; swap for a real tokenizer in prod).
This is the MemGPT virtual-context idea (Packer et al., 2023): compress/evict/page under a hard cap.

## 3. Implementation
- `Segment` with `pinned`, `priority`, `tokens`; `assemble()` returns the context plus which
  segments were included / compressed / paged out.
- `_summarize` uses the LLM when available, else deterministic head-truncation (still reduces tokens,
  so the mechanism is testable offline).
- The budget/eviction logic is **deterministic and key-independent**.

## 4. Evaluation (`app/eval.py`)
| Metric | Meaning |
|---|---|
| `pinned_preserved` | pinned goal + key-fact survive assembly under pressure |
| `key_fact_present` | the pinned "ACC-42" string is actually in the context |
| `eviction_happened` | at least one low-priority segment was compressed/paged |
| `budget_respected_nonpinned` | non-pinned content fits the budget |

Deterministic + key-independent.

## 5. Results

| Mode | pinned_preserved | key_fact_present | eviction_happened | budget_respected |
|---|---|---|---|---|
| offline | _run `python -m app.eval`_ | | | |

## 6. Limitations
- Whitespace token count ≈ real tokenizer but not exact; use the model's tokenizer in production.
- Summarization is lossy; the pinned set is the protection, but choosing what to pin is heuristic.
- No learned relevance — priority is a fixed ordering, not task-adaptive.
- Paged-out recall (page-in on later reference) is modeled but not wired to a live retrieval query here.

## 7. References
- Packer, Wooders, Lin, et al. *MemGPT: Towards LLMs as Operating Systems.* 2023.
- Context-engineering / prompt-compression literature.
- Related: **#04** Conversational (history compaction), **#14/#15** memory recall, **#18** consolidation.
