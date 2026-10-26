# Project 21 — Self-querying / metadata-filtered retrieval

The model turns a natural question into a structured filter + semantic query, so
retrieval respects metadata (year, author, topic).

## What it teaches
- NL → structured query (reuses structured outputs from Project 4).
- Metadata filtering before vector search.
- Constraining the model to a known schema (no invented fields).
- Graceful fallback to unfiltered search when a filter matches nothing.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "What did Smith write about retrieval in 2023?" → see the parsed filter.
- Ask for a year with no docs → watch the fallback.

## Mastered when…
Metadata-constrained questions return correctly scoped results and degrade
gracefully to unfiltered search.
