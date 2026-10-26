"""
Project 42 — Claude Agent SDK: a production-shaped agent loop.

The Claude Agent SDK is the harness behind Claude Code, packaged as a library. It
gives you a batteries-included agent loop with built-in tools (file read/write,
bash, search), automatic context management, permission gating, and subagents —
things the API-level frameworks make you build.

This is a DIFFERENT package from the Anthropic API SDK used elsewhere in this
course (`anthropic`). Here we use `claude-agent-sdk`.

Prereqs:
  - Node.js + the Claude Code CLI available on PATH (the SDK drives it).
  - pip install -r requirements.txt

Run:
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import anyio
from claude_agent_sdk import ClaudeAgentOptions, query


async def run(prompt: str) -> None:
    # Permission + tool configuration. Least privilege by default: we only allow
    # read-ish tools here. Expand deliberately, never blanket-allow.
    options = ClaudeAgentOptions(
        system_prompt="You are a careful coding assistant. Explain what you do.",
        allowed_tools=["Read", "Glob", "Grep"],   # no Write/Bash in this demo
        permission_mode="default",                 # prompts before risky actions
        max_turns=6,
    )

    # query() drives the full agent loop: tool calls, context management, etc.
    async for message in query(prompt=prompt, options=options):
        # Messages stream as the agent works. Print any text content.
        for block in getattr(message, "content", []) or []:
            text = getattr(block, "text", None)
            if text:
                print(text, end="", flush=True)
    print()


def main() -> None:
    print("Claude Agent SDK demo (read-only tools). Example task below.")
    print("Task: 'List the Python files in this folder and summarize what main.py does.'\n")
    anyio.run(run,
              "List the Python files in the current folder and summarize what main.py does.")


if __name__ == "__main__":
    main()
