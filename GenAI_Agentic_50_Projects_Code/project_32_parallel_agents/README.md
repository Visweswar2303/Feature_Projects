# Project 32 — Parallel agents + map-reduce (fan-out/fan-in)

Summarize N documents concurrently, then synthesize — using LangGraph's `Send`
API to fan out one worker per doc and a reducer to merge results safely.

## What it teaches
- Fan-out/fan-in (map-reduce) in a graph.
- The `Send` API for dynamic parallel dispatch.
- Why the collecting field needs an **append reducer** (concurrent writes).
- Model tiering: cheap workers, strong synthesizer.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Add more docs and watch all workers run in parallel.
- Remove the `operator.add` reducer on `summaries` → see results clobber each
  other (the bug reducers prevent).

## Mastered when…
N documents process concurrently and synthesize correctly, faster than
sequential.
