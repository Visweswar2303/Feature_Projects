"""
Project 16 — Code-execution agent (sandboxed).

The agent writes Python and runs it to answer data questions, then reads the
output and iterates. Running model-written code is powerful and dangerous, so we
use Claude's SERVER-SIDE code execution tool — the code runs in Anthropic's
sandbox, never in your process. This is the safe default.

(If you later want to run code locally, do it ONLY in a locked-down container
with no network, a CPU/memory/time cap, and a scratch-only filesystem. The README
explains why.)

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

# Server-side code execution. The model writes code; Anthropic runs it in a
# sandbox and returns stdout/stderr. No local execution of model-generated code.
CODE_TOOL = [{"type": "code_execution_20260521", "name": "code_execution"}]
CODE_BETA = ["code-execution-2025-08-25"]

SYSTEM = (
    "You are a data analyst. When a question needs computation or data wrangling, "
    "WRITE AND RUN Python with the code_execution tool rather than guessing. "
    "If your code errors, read the error and fix it. Give a clear final answer."
)


def analyze(client: anthropic.Anthropic, question: str) -> str:
    messages = [{"role": "user", "content": question}]

    while True:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=2048,
            betas=CODE_BETA,
            system=SYSTEM,
            tools=CODE_TOOL,
            messages=messages,
        )
        # Show code runs as they happen.
        for block in resp.content:
            if block.type == "server_tool_use" and block.name == "code_execution":
                code = block.input.get("code", "")
                print("   [running code]\n" + "\n".join("     " + ln for ln in code.splitlines()))

        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "pause_turn":
            continue  # resume long server-tool runs
        return "".join(b.text for b in resp.content if b.type == "text")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    print("Sandboxed code-execution analyst. Ask a data/compute question, or 'quit'.")
    print("Try: 'Generate 1000 samples from a normal dist (mean 5, sd 2) and give "
          "the mean, median, and 95th percentile.'\n")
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
        print(f"\nclaude > {analyze(client, q)}\n")


if __name__ == "__main__":
    main()
