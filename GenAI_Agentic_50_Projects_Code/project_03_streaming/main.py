"""
Project 3 — Streaming responses + a typing UI.

Instead of waiting for the whole reply, stream it token-by-token so the UI feels
alive. This also teaches the event model you'll rely on later to watch an agent's
tool calls unfold in real time.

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
SYSTEM_PROMPT = "You are a helpful assistant. Give rich, multi-sentence answers."


def stream_once(client: anthropic.Anthropic, messages: list[dict]) -> str:
    """Stream one assistant reply, printing text deltas as they arrive.

    Returns the fully accumulated text so the caller can store it in history.
    (If you forget to accumulate, you stream nicely but have nothing to save.)
    """
    print("claude > ", end="", flush=True)
    accumulated: list[str] = []

    # The streaming helper yields typed events. text_stream is the convenient
    # path: it hands you just the text deltas. We still accumulate them.
    with client.messages.stream(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=messages,
    ) as stream:
        for text_delta in stream.text_stream:
            accumulated.append(text_delta)
            # flush=True is what makes it look streamed in a terminal.
            print(text_delta, end="", flush=True)

        # After the loop, get the final message object for usage/stop_reason.
        final = stream.get_final_message()

    print()  # newline after the streamed text
    u = final.usage
    print(f"   [tokens in={u.input_tokens} out={u.output_tokens} "
          f"stop={final.stop_reason}]\n")
    return "".join(accumulated)


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic()
    messages: list[dict] = []
    print("Streaming chat. Type a message, or 'quit'. Ctrl-C cancels a stream.\n")

    while True:
        try:
            text = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if text.lower() in {"quit", "exit", "q"}:
            return
        if not text:
            continue

        messages.append({"role": "user", "content": text})
        try:
            answer = stream_once(client, messages)
        except KeyboardInterrupt:
            # Clean handling of Ctrl-C mid-stream: drop the half-finished turn.
            print("\n   [stream cancelled]\n")
            messages.pop()  # remove the user msg we never got a reply to
            continue

        messages.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    main()
