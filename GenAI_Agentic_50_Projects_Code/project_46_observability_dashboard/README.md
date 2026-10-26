# Project 46 — Observability & cost/latency dashboard

Instrument an agent: per-call spans, token/cost accounting, latency, p95, and
cost-by-model — with an alert threshold. Self-contained.

## What it teaches
- Tracing spans around every model call.
- Cost accounting from `response.usage` + a price table.
- Latency profiling (total + p95) and cost-by-model.
- Alert thresholds — the start of real ops.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Production note
Ship spans to LangFuse or LangSmith instead of printing — set their env keys and
wrap the client. Keep the price table in sync with current pricing.

## Mastered when…
You can answer "what did this run cost and what was its p95 latency?" from your
own instrumentation.
