# Conversational Agent with Tools — Research Notes

> Project #04 · Category: Agent Fundamentals
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

A real assistant is multi-turn: follow-ups depend on prior turns, not every turn needs a tool, and
history grows past the context window. Research question: can a cheap act-vs-answer decision plus a
token-budgeted context manager with **pinning** keep a tool-using assistant both efficient (few
needless tool calls) and coherent (follow-ups resolved, load-bearing facts never lost)?

## 2. Method — outer dialogue loop over the tool loop

- **Act-vs-answer classifier** `needs_tool(turn)` decides whether a turn enters the tool loop (cf.
  #02) or is answered directly. Avoiding needless tool calls is a measurable efficiency win.
- **Dialogue state** per session: raw recent turns, a set of **pinned entities** (names, explicit
  `my X is Y` facts), and a **rolling summary** of evicted turns.
- **Context manager** `compact()`: when history exceeds a token budget, summarize the oldest turns
  into the rolling summary and keep the most recent `keep_recent` verbatim. Pinned entities live
  OUTSIDE the evictable turns, so they are structurally guaranteed to survive — the key invariant
  against the classic "summary dropped the thing we needed" failure (see working memory, #17).

## 3. Implementation (`app/agent.py`)
- `chat(turn, session, max_steps) -> TurnTrace`; persistent `_SESSIONS` keyed by session id.
- `needs_tool` — keyword + arithmetic-pattern classifier.
- `_extract_entities` — pins Capitalized tokens and `my X is Y` facts.
- `compact` — token-budgeted rolling summarization with verbatim recent window; pins preserved.
- Tool turns reuse the shared `run_tool_loop` (real tools); answer turns use `_llm.complete` with the
  assembled context (summary + pins + recent).

## 4. Evaluation (`app/eval.py`)

| Metric | Definition | Key-independent? |
|---|---|---|
| `act_decision_accuracy` | classifier vs gold labels | yes |
| `unnecessary_tool_rate` | chit-chat turns that wrongly called tools | yes |
| `pin_retention` | pinned entity survives forced compaction | yes (structural) |

All three are measurable without an API key. `pin_retention` seeds a pinned fact, floods the session
past the budget to force compaction, and asserts the fact is still present. Answer-quality (follow-up
resolution) is best judged with a key.

## 5. Results (key-independent; fill from your run)

| Metric | Value |
|---|---|
| act_decision_accuracy | _run eval_ |
| unnecessary_tool_rate | _run eval_ |
| pin_retention | True (expected) |

## 6. Limitations
- `needs_tool` is heuristic; a learned classifier would catch cases keywords miss.
- Entity pinning is regex-based (Capitalized tokens over-capture); a NER model would be cleaner.
- Summarization is lossy by nature — pins mitigate but don't eliminate information loss.

## 7. References
- Packer et al. *MemGPT: Towards LLMs as Operating Systems.* 2023 (virtual context / paging — #17).
- Condense-question / history rewriting patterns for conversational retrieval.
- Related: **#02** Function-Calling (inner loop), **#17** Working-Memory manager, **#14** Episodic memory.
