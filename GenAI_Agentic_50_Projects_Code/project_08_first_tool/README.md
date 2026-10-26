# Project 8 — Your first tool call (manual loop)

Give the model ONE tool and handle the tool-use handshake by hand. This is the
atom of every agent, and the bridge into Tier 2.

## What it teaches
- Tool/function calling: the `tools` param and `input_schema`.
- The handshake: `stop_reason == "tool_use"` → run the tool → return a
  `tool_result` block (with the matching `tool_use_id`) → call again.
- Why it's a **loop** (the model may want tools more than once).
- Returning tool errors **as data** so the model can recover.
- A `MAX_ITERS` guard against runaway loops.
- Safe evaluation (AST parse, never `eval()`).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "What is 17% of 240, plus 36?" — watch the `[tool_use]` / `[result]` trace.
- Ask something needing two calculations and see the loop run twice.
- Weaken the tool `description` and watch the model stop using it correctly.

## Mastered when…
You can draw the tool-use handshake from memory and explain why the loop is
necessary. **This is exactly what `create_react_agent` / AgentExecutor automate
in Project 9–10** — you'll now understand what they hide.
