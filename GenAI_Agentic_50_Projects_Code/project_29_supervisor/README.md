# Project 29 — Supervisor pattern

A supervisor agent delegates to specialized workers (researcher / writer /
reviewer) and decides when the task is done. The backbone of most production
multi-agent systems.

## What it teaches
- Supervisor/orchestrator topology; each worker is a node with a focused role.
- Delegation via structured decisions (`next` worker + `instruction`).
- Workers report back to the supervisor through shared state.
- Step budget + a clear `FINISH` condition to avoid ping-ponging.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "Write a short blog intro about why unit tests matter." — watch
  researcher → writer → reviewer → FINISH.

## Mastered when…
A task flows across workers under supervisor control and terminates cleanly.
