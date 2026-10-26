# Project 13 — Reflection agent: self-critique then revise

Draft → critique against a rubric → revise, bounded by max rounds.

## What it teaches
- The reflection pattern (self-critique quality loop).
- Why an **explicit rubric** is essential (vague rubric → vague critique).
- Structured critique (`passed` + `issues`) via structured outputs.
- Bounded iteration (a "good enough" / max-rounds stop).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Give a task with multiple requirements and watch issues get fixed per round.
- Loosen the rubric and see it pass on round 1; tighten it and see more rounds.

## Mastered when…
Revised outputs measurably beat first drafts on your rubric within a bounded
number of loops. (In Tier 4 this same loop becomes a LangGraph cycle.)
