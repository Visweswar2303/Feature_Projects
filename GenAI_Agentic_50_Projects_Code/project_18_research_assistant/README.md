# Project 18 — Capstone: personal research assistant

Combines all of Tier 2 into one single agent that turns a topic into a cited,
self-revised research brief and remembers it.

## What it teaches
- Integration/composition of: plan (P14) + web gather (P11) + draft & reflect
  (P13) + persistent memory (P15).
- Keeping the plan as the spine so the agent doesn't wander.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "The current state of solid-state batteries."
- Watch it plan subtopics → research each with web tools → draft → refine.

## Mastered when…
One agent turns a topic into a well-cited, self-revised brief and remembers it.
**You're ready for multi-agent (Tier 4).**
