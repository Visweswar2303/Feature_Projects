# Project 15 — Persistent long-term memory (vector-backed)

An agent whose memory survives restarts: facts are embedded and stored on disk,
then relevant ones are retrieved into context each session.

## What it teaches
- Long-term memory = retrieval over past interactions.
- Write vs. recall: a `remember` tool lets the model choose what to persist.
- Persisting a FAISS index + JSON sidecar to disk.
- A relevance threshold so stale/irrelevant memories don't flood the prompt.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "I'm allergic to peanuts and I love jazz." → quit → **re-run** → "suggest a
  snack and some music." It recalls across sessions.
- Delete the `memory_store/` folder to reset.

## Mastered when…
The agent recalls a fact from a previous run and uses it correctly.
