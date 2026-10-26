# Project 11 — Web search + fetch agent

Give the agent real reach using Claude's server-side `web_search` / `web_fetch`
tools (executed by Anthropic — no separate search API key).

## What it teaches
- Server-side tools: declared in `tools`, run by Anthropic, results returned inline.
- Capping usage with `max_uses` (cost + latency control).
- Handling `pause_turn` to resume long server-tool runs.
- Grounding: requiring a cited `Sources:` list.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Note on alternatives
If you want to build the tools yourself (a search API like Tavily + your own
fetcher), that's the "hand-wrapped tool" version — do it as an exercise and
compare. The server-side tools here are the fastest path to a working research
agent.

## Mastered when…
The agent answers a current-events question with correct, cited sources and keeps
within its usage caps.
