"""
Project 1 — Hello Claude: a one-call CLI assistant.

Teaches the atom of every GenAI app: one request to the Messages API, and what
the response actually looks like (a *list of content blocks*, not a string).

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...   # or use a .env file
    python main.py
"""

import os
import sys

import anthropic
from dotenv import load_dotenv

# Default model for this whole course. Opus 5.5 is the current, most capable
# general model. We never hard-code the API key — it comes from the environment.
MODEL = "claude-opus-5-5"

SYSTEM_PROMPT = (
    "You are a concise, friendly CLI assistant. "
    "Answer in plain text, no markdown headers. Keep replies under ~120 words "
    "unless the user asks for more."
)


def main() -> None:
    load_dotenv()  # reads ANTHROPIC_API_KEY from a .env file if present

    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY (export it, or put it in a .env file).")

    # The SDK reads ANTHROPIC_API_KEY from the environment automatically.
    client = anthropic.Anthropic()

    print("Hello Claude CLI. Type a question, or 'quit' to exit.\n")

    while True:
        try:
            user_text = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return

        if user_text.lower() in {"quit", "exit", "q"}:
            print("bye")
            return
        if not user_text:
            continue

        # ── The one call ──────────────────────────────────────────────
        # system  = persona + constraints (NOT a user message)
        # messages = the conversation; here, a single user turn
        # max_tokens = hard ceiling on the REPLY length
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_text}],
        )

        # response.content is a LIST of blocks. For a plain answer there is
        # usually one text block, but you must still iterate / pick it out.
        answer = "".join(
            block.text for block in response.content if block.type == "text"
        )
        print(f"\nclaude > {answer}\n")

        # Make cost visible from day one. stop_reason tells you WHY it stopped:
        # 'end_turn' = finished naturally, 'max_tokens' = got cut off (raise the cap).
        u = response.usage
        print(
            f"   [tokens in={u.input_tokens} out={u.output_tokens} "
            f"stop={response.stop_reason}]\n"
        )


if __name__ == "__main__":
    main()
