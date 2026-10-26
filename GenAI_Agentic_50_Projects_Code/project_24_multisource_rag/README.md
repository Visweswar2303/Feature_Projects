# Project 24 — Multi-source agentic RAG (docs + SQL + web)

Route each question to the right source — vector docs, SQL (text-to-SQL), or live
web — and answer from it.

## What it teaches
- Source routing with LangGraph conditional edges.
- Text-to-SQL over a local SQLite DB.
- Tool-as-retriever (web search) alongside vector + SQL.
- SQL safety: SELECT-only guard (never run model-written writes).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- SQL: "Which region had the most total revenue?"
- Docs: "What is the refund policy?"
- Web: "What's today's date in Tokyo?"

## ⚠️ Safety
Text-to-SQL on untrusted input is an injection risk. This demo enforces
read-only SELECT and an in-memory DB. In production use a read-only DB role.

## Mastered when…
A mixed question pulls numbers from SQL and reasons from docs, routed correctly.
