# Project 27 — LangGraph fundamentals

A deterministic 3-node graph (intake → process → format) with typed state and a
reducer field. The machinery everything else in Tier 4 builds on.

## What it teaches
- `StateGraph`, `TypedDict` state, node functions, `START`/`END`.
- Nodes return **partial** state updates, not the whole state.
- **Reducers**: `Annotated[list[str], operator.add]` appends instead of
  overwriting (watch the `log` field grow across nodes).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Remove the `Annotated[..., operator.add]` on `log` and watch entries overwrite
  instead of appending — that's what reducers fix.

## Mastered when…
You can explain how state mutates across nodes and why reducers exist.
