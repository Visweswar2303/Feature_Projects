# Project 14 — Plan-and-execute agent

Separate thinking from doing: a strong planner makes steps, a cheap executor runs
them, and the planner re-plans when a step fails.

## What it teaches
- Planner/executor split and task decomposition.
- **Model tiering**: strong model (`claude-opus-5-5`) for planning, cheap/fast
  (`claude-haiku-5-5`) for execution.
- Re-planning when reality diverges from the plan.
- Reusing structured output (Project 4) to get a clean step list.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- A multi-part arithmetic goal to see steps execute via the calculator.
- Introduce an impossible step in a goal and watch it re-plan.

## Mastered when…
The agent completes a multi-step goal and visibly re-plans when a step fails.
