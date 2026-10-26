# Project 38 — CrewAI hierarchical process + custom tools

CrewAI's take on the supervisor pattern: a manager agent delegates dynamically,
plus a custom tool. Compare to your LangGraph supervisor (Project 29).

## What it teaches
- `Process.hierarchical` with a `manager_llm` that assigns work.
- Defining a custom CrewAI tool with `@tool`.
- When CrewAI's managed delegation is "good enough" vs. LangGraph control.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py "plan a simple 3-day Lisbon itinerary"
```

## Mastered when…
You can state when CrewAI hierarchical suffices vs. when you'd reach for
LangGraph.
