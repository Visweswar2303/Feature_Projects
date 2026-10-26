# Project 22 — Corrective RAG (CRAG) — first LangGraph build

A graph that grades retrieval relevance and self-corrects to web search when the
local docs don't cover the question.

## What it teaches
- **LangGraph**: `StateGraph`, typed `State`, nodes, edges, `START`/`END`.
- Conditional routing (relevant → generate, else → web fallback).
- A relevance grader (structured output).
- Your first cyclic/agentic retrieval control flow.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- In-corpus: "What does WidgetPro's free tier allow?" → answered locally.
- Off-topic: "Who won the last football world cup?" → detected irrelevant →
  web fallback.

## Mastered when…
On an out-of-corpus question the graph detects irrelevance and self-corrects to
a web fallback. **You now think in graphs — Tier 4 builds on this.**
