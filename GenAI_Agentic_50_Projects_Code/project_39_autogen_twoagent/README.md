# Project 39 — AutoGen: two-agent conversation

AutoGen's core pattern: an AssistantAgent and a UserProxyAgent converse (the
proxy executes code) until a TERMINATE signal.

## What it teaches
- Conversable agents; conversation-as-protocol.
- UserProxyAgent code execution + a termination condition.
- The assistant-writes-code / proxy-runs-it loop.

## Setup note
AutoGen's package naming shifts across versions. This targets the
`autogen`/`autogen-agentchat` line with `api_type="anthropic"`. If your installed
version differs, check its docs for the Anthropic client config — the *pattern*
(AssistantAgent + UserProxyAgent + `initiate_chat`) is the lesson.

## ⚠️ Safety
`code_execution_config` runs code locally. For anything beyond toy tasks, set
`use_docker=True` or run in an isolated container (see Project 16's safety notes).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Mastered when…
The two agents converse to a working solution and stop on a clean termination.
