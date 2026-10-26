# Project 10 — The same agent in LangChain

Rebuild Project 9 with LangChain's tool-calling agent and diff the two.

## What it teaches
- LangChain's `@tool` decorator, `create_tool_calling_agent`, `AgentExecutor`.
- Docstrings become tool descriptions (same rule as Project 9's schemas).
- Where your hand-written loop went: **inside** `AgentExecutor`.
- Reading the `verbose=True` trace and mapping it to your Project 9 logs.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Run the SAME task as Project 9. Compare the verbose trace to your manual logs.
- Make a docstring vague and watch tool selection degrade.

## Mastered when…
You can point at each LangChain piece and say which line of your hand-built loop
it replaced.
