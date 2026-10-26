# Episodic-Memory Agent — Research Notes

> Project #14 · Category: Memory & State
> Companion to `README.md` (design spec), `app/agent.py`, `app/eval.py`.

## 1. Problem statement
A stateless agent forgets every prior interaction. We want an agent that **stores specific past
events** and **recalls the relevant ones** in a later turn or session, so behavior is continuous and
personalized. Research question: what recall policy surfaces the *right* past episode — pure
relevance? pure recency? a blend?

## 2. Method — a memory stream with blended recall
Following the generative-agents memory stream (Park et al., 2023), each interaction becomes an
**episode** `e = (ts, summary, salience)`. For a query `q`, recall scores every episode:

```
score(e,q) = w_r · relevance(e,q) + w_t · recency(e) + w_s · salience(e)
```

- **relevance(e,q)** — Jaccard overlap of content tokens (stopword-filtered): `|T_e ∩ T_q| / |T_e ∪ T_q|`.
  (A lexical proxy for the embedding similarity used in the full system; deterministic + key-free.)
- **recency(e)** — exponential decay `exp(-ln2 · age_days / H)` with half-life `H = 30d`. An episode
  loses half its recency weight every `H` days.
- **salience(e)** — importance set at encode time (0.5 default; 0.8 when the user says
  "remember/prefer/always/never").

Top-k episodes are injected into the answer context. Weights `(w_r,w_t,w_s) = (0.6,0.2,0.2)` bias
toward relevance while letting recency break ties — the classic tradeoff.

## 3. Implementation
- **Real persistence**: `app/tools.py::sqlite_query` backs a real `episodes` table; episodes survive
  across `run_agent`/`recall` calls and process restarts.
- `encode_episode(interaction, salience)` → summarize (LLM, or raw text in mock) → insert row.
- `recall(query, k)` → compute the blended score over all rows → top-k. Pure Python math, so it is
  **deterministic and key-independent** (verifiable without an API key).
- PII flagging: episodes matching an SSN/email pattern are tagged (`pii=1`) for retention policy.
- The LLM is used only for episode summarization and final answer composition.

## 4. Evaluation (`app/eval.py`)
Seeds a fixed episode set with controlled timestamps, then measures:

| Metric | Meaning |
|---|---|
| `recall_precision@3` | fraction of probe queries whose gold episode is in top-3 |
| `recency_sensitivity_ok` | of two equally-relevant episodes, the newer ranks first (recency term active) |
| persistence | episodes read back across separate `recall()` calls (real DB) |

Because recall is deterministic lexical+time math, these numbers measure the **memory mechanism**
directly and are valid with no API key.

## 5. Results

| Mode | recall_precision@3 | recency_sensitivity |
|---|---|---|
| mock/offline | _run `python -m app.eval`_ | _run it_ |

(Deterministic; the same with or without a key since scoring is key-independent.)

## 6. Limitations
- Lexical relevance misses paraphrase/synonymy that embeddings would catch (upgrade: swap Jaccard for
  a bi-encoder cosine; interface is isolated in `_relevance`).
- No consolidation/forgetting here (that is project #18) — the store grows unbounded.
- Salience is heuristic, set once; a learned importance model would be better.
- PII detection is a coarse regex, not a full detector.

## 7. References
- Park, O'Brien, Cai, Morris, Liang, Bernstein. *Generative Agents.* UIST 2023 (memory stream:
  relevance + recency + importance retrieval).
- Packer et al. *MemGPT: Towards LLMs as Operating Systems.* 2023 (virtual context / paging).
- Related: **#15** Semantic-Memory (facts vs events), **#17** Working-Memory (context budget),
  **#18** Consolidation (forgetting), **#19** Shared-Memory (concurrency).
