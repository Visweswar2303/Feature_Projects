# Project 25 — Knowledge-graph / GraphRAG retrieval

Extract (entity, relation, entity) triples into a graph and answer multi-hop
questions by traversing it.

## What it teaches
- Entity/relation extraction (structured output again).
- Building a directed graph with networkx.
- Multi-hop reasoning via bounded graph traversal.
- Why GraphRAG answers relationship questions flat RAG can't.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "How is Alice connected to the Falcon drone?" (Alice→Acme→Beta Corp→Zephyr→Falcon).
- A single-hop question to contrast.

## Mastered when…
A multi-hop question (A→B→C) is answered via traversal where flat RAG fails.
Watch for noisy extraction — normalize entity names, bound the hops.
