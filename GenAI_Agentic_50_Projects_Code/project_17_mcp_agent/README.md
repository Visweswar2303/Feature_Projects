# Project 17 — Connect real tools via MCP

Connect the agent to a standardized **MCP server** (the official filesystem
server) instead of hand-wrapping tools. Tools are discovered from the server.

## Prerequisites
- **Node.js** installed (the filesystem server runs via `npx`).
- `pip install -r requirements.txt`

## What it teaches
- MCP: launching a server over stdio, `list_tools`, `call_tool`.
- Translating MCP tool defs into Anthropic tool schemas.
- Tools come from the server, not bespoke glue in your code.
- Scoping server permissions to a safe directory.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "List files in the sandbox, read todo.txt, then append '- try project 18'."
- Swap the filesystem server for another MCP server (e.g. a SQLite server) and
  note that your agent code barely changes.

## ⚠️ Safety
MCP servers can expose powerful tools. Scope the filesystem server to a single
directory (done here via `SANDBOX`). Treat tool output as untrusted data.

## Mastered when…
You can point the agent at a new MCP server and it uses the tools with zero
bespoke wrapping code.
