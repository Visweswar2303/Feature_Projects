# Project 33 — Subgraphs & hierarchical teams

Compose graphs within graphs: a top-level pipeline delegates to a research team
and a writing team, each itself a compiled subgraph.

## What it teaches
- Subgraphs: build small graphs independently, embed them as nodes.
- Hierarchical "team of teams" structure.
- Encapsulated state per team; mapping state at the parent/child boundary.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Run a topic and watch each team run in turn.
- Add a third team (e.g. "fact-check team") as another subgraph without touching
  the others — that's the modularity payoff.

## Mastered when…
You can add a new team as a subgraph without touching the existing ones.
