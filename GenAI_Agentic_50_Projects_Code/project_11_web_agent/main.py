"""
Project 11 — Tool design: a real web-search + fetch agent.

Gives the agent genuine reach using Claude's SERVER-SIDE web tools (web_search,
web_fetch). These run on Anthropic's infrastructure — no API keys for a separate
search provider, and the model decides how many searches/fetches to make.

The lesson is TOOL DESIGN + grounding: we require cited sources and cap usage.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys

import anthropic
from dotenv import load_dotenv

MODEL = "claude-opus-5-5"

# Server-side tools: declared in `tools`, executed by Anthropic, results come
# back as content blocks in the SAME response. max_uses caps cost/latency.
WEB_TOOLS = [
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 4},
    {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3},
]

SYSTEM = (
    "You are a research assistant. Use web_search to find current information and "
    "web_fetch to read promising pages. Always finish with a short answer followed "
    "by a 'Sources:' list of the URLs you actually used. If unsure, say so."
)


def research(client: anthropic.Anthropic, question: str) -> str:
    """One call — the server runs the search/fetch loop and returns the answer.

    Note the stop_reason can be 'pause_turn' on long server-tool runs; we loop to
    resume until we get a normal end.
    """
    messages = [{"role": "user", "content": question}]

    while True:
        resp = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system=SYSTEM,
            tools=WEB_TOOLS,
            messages=messages,
        )
        # Surface what the model did (searches/fetches appear as result blocks).
        for block in resp.content:
            if block.type == "server_tool_use":
                print(f"   [{block.name}] {block.input}")

        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "pause_turn":
            # Long-running server tools: resume by sending the turn back.
            continue

        return "".join(b.text for b in resp.content if b.type == "text")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic()
    print("Web research agent (server-side search + fetch). Ask a question, or 'quit'.")
    print("Try: 'What are the headline features of the latest Python release?'\n")

    while True:
        try:
            q = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if q.lower() in {"quit", "exit", "q"}:
            return
        if not q:
            continue
        print(f"\nclaude > {research(client, q)}\n")


if __name__ == "__main__":
    main()
