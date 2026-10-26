# Project 40 — AutoGen GroupChat: a team with a manager

Several agents + a GroupChatManager that picks who speaks next. AutoGen's
orchestration, contrasted with LangGraph edges and CrewAI delegation.

## What it teaches
- `GroupChat` + `GroupChatManager` and speaker selection.
- Turn-based agent coordination with a termination signal.
- Capping rounds to control cost.

## Setup note
Same AutoGen version caveat as Project 39 — the pattern is the lesson.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Mastered when…
A GroupChat completes a collaborative task with sensible turn-taking and a clean
stop.
