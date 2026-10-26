# Project 36 — Capstone: autonomous multi-agent analyst

Combines all of Tier 4 into one graph: parallel researchers → analyst → HITL
approval → writer, with checkpointing and a trace.

## What it teaches
- Full multi-agent integration: fan-out (P32) + HITL (P31) + checkpoint (P30) +
  trace (P35).
- A step/token budget and a human approval gate before finalizing.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "Should we launch a freemium tier for our note-taking app?"
- Watch 4 researchers run in parallel → analysis → you approve → report.

## Mastered when…
The system autonomously produces a human-approved analytical report and you can
resume/trace any run. **You own LangGraph multi-agent.**
