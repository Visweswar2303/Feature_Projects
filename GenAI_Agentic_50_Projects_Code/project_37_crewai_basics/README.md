# Project 37 — CrewAI basics: role-based agents & tasks

A crew of role-defined agents (researcher → writer → editor) running sequential
tasks. CrewAI's role/goal/backstory model vs. LangGraph's state/nodes.

## What it teaches
- CrewAI `Agent` (role/goal/backstory), `Task`, `Crew`, `Process.sequential`.
- How outputs chain between tasks.
- The trade-off: CrewAI is terse but gives less control than LangGraph.

## Notes
- CrewAI uses LiteLLM → model string `anthropic/claude-opus-5-5`, key from
  `ANTHROPIC_API_KEY`.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py "the benefits of strength training for runners"
```

## Mastered when…
A 3-role crew produces a finished artifact and you can articulate CrewAI's model
vs. LangGraph's.
