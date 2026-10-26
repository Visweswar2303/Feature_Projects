# Project 35 — Streaming + observability for multi-agent graphs

Stream per-node updates live and record a latency/token trace per node, so you
can see which agent did what and what it cost.

## What it teaches
- `graph.stream(stream_mode="updates")` for live per-node events.
- Lightweight tracing (latency + tokens) via a node wrapper and a reducer field.
- Finding the slowest/most expensive node.
- Optional hosted tracing with LangSmith (env vars, zero code change).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```
For hosted traces: `export LANGSMITH_TRACING=true LANGSMITH_API_KEY=...`

## Mastered when…
You can watch a run live and later read its trace to explain every decision and
cost.
