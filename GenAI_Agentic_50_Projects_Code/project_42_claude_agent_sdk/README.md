# Project 42 — Claude Agent SDK: a production-shaped agent

Build an agent on the **Claude Agent SDK** (the harness behind Claude Code) —
built-in tools, context management, permission gating, subagents.

## Important: this is a different package
- Everywhere else this course uses `anthropic` (the API SDK).
- This project uses `claude-agent-sdk` — a separate, batteries-included agent
  harness. It drives the Claude Code engine.

## Prerequisites
- Node.js and the Claude Code CLI on your PATH (the SDK uses it).
- `pip install -r requirements.txt`

## What it teaches
- A first-party, production-grade agent loop.
- Permission modes and least-privilege tool allow-lists.
- Automatic context compaction on long runs; subagents for subtasks.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```
Docs: code.claude.com/docs/en/agent-sdk

## Mastered when…
Your agent runs a multi-step task with sane permissions and you understand how
its context management differs from the manual loops you built earlier.
