# Tool-Use Router Agent — Research Notes

> Project #03 · Category: Agent Fundamentals
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

With a large toolbox, putting every tool spec in the prompt (a) costs tokens on every round and
(b) degrades selection accuracy as the model is distracted by irrelevant tools. Research question:
can a cheap retrieval step over tool descriptions preserve selection recall while cutting spec
tokens, with reroute as a safety net against routing misses?

## 2. Method — retrieve-then-call

Two stages:
1. **Route** — score every tool against the request and keep the top-k. We use a dependency-free
   lexical retriever: tokenize tool `name + description`, compute document frequencies, and score a
   tool by the **IDF-weighted overlap** between query tokens and tool tokens,
   `score(tool) = Σ_{t ∈ q ∩ tool} idf(t)`, `idf(t) = log((1+N)/(1+df(t))) + 1`. Top-k by score form
   the candidate set. (Embeddings would swap in here; lexical is used so the project is fully offline
   and deterministic.)
2. **Call** — run the native function-calling loop (cf. #02) advertising only the candidate specs.
   If the model requests a tool outside the candidates, or none fits, **reroute**: widen k and
   re-retrieve, bounded by `max_reroutes`.

The research pay-off is measured as **routing recall@k** (did the needed tool make the candidate
set?) traded against **spec-token savings** vs. advertising the full toolbox.

## 3. Implementation (`app/agent.py`)
- `route(query, tool_names, k, score_floor)` — the IDF-overlap retriever (real, inspectable).
- `_build_index` computes df/idf over tool docs; `_spec_token_estimate` measures advertised tokens.
- `run_router(task, max_steps, k, max_reroutes)` — retrieve → function-calling loop → reroute on miss.
- Trace records candidates, reroutes, and routed-vs-full spec-token counts for savings accounting.

## 4. Evaluation (`app/eval.py`)

| Metric | Definition |
|---|---|
| `routing_recall@k` | fraction of tasks whose expected tool ∈ top-k |
| `mean_token_savings` | mean `1 − routed_spec_tokens / full_spec_tokens` |

**These routing metrics are key-independent** — the retriever is lexical, so `python -m app.eval`
reports REAL numbers even with no API key. Vary `--k` to trace the recall/savings trade-off
(the classic retrieval operating curve). Baseline = advertise all tools (recall 1.0, savings 0).

## 5. Results (key-independent; fill from your run)

| k | routing_recall@k | mean_token_savings |
|---|---|---|
| 2 | _run eval_ | |
| 4 | _run eval_ | |
| 8 (=all) | 1.0 | 0.0 |

## 6. Limitations
- Lexical routing misses paraphrases an embedding retriever would catch; swap `route` for a
  bi-encoder for production (the interface is isolated).
- Reroute widens k but can't recover a tool mis-described in its spec.
- Single-stage (no coarse intent classifier first); fine for small/medium catalogs.

## 7. References
- Patil et al. *Gorilla: LLM Connected with Massive APIs.* 2023 (tool retrieval at scale).
- Qin et al. *ToolLLM / ToolBench.* 2023 (retrieval over large tool sets).
- Robertson & Zaragoza. *BM25 / IDF weighting* (the lexical scoring lineage).
- Related: **#02** Function-Calling (the inner loop), **#26** MCP dynamic tool discovery.
