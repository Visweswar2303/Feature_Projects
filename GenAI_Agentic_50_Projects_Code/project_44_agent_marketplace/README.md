# Project 44 — Capstone: cross-framework agent marketplace

A router dispatches each request to the best agent — plain Claude loop (coding),
LangGraph (research), CrewAI (content) — all behind one `run(request) -> str`
interface.

## What it teaches
- A unified interface contract across heterogeneous frameworks.
- Request routing/classification.
- Normalizing outputs regardless of the underlying framework.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- coding: "how do I reverse a linked list in Python?"
- research: "explain how mRNA vaccines work"
- content: "tagline for an eco water bottle"

## Mastered when…
A single endpoint routes to the right agent regardless of its underlying
framework. **You're framework-agnostic now.**
