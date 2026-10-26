"""
Project 2 — Multi-turn chat with your own memory buffer.

The API is STATELESS: it remembers nothing between calls. "Memory" is just a
list of messages you resend every turn. This project makes you own that list —
and handle the fact that the context window is finite by trimming old turns.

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
SYSTEM_PROMPT = "You are a helpful assistant with a good memory of this chat."

# When the running history is estimated above this many tokens, we trim the
# oldest turns. Real apps size this to the model's window; we keep it small so
# you can SEE trimming happen in a short chat.
TOKEN_BUDGET = 1500


class Conversation:
    """Holds the message history you resend on every request."""

    def __init__(self, client: anthropic.Anthropic):
        self.client = client
        self.messages: list[dict] = []

    def _estimate_tokens(self) -> int:
        """Ask the API exactly how many input tokens the current history is.

        count_tokens is a cheap, dedicated endpoint — far better than guessing
        with len(text)//4.
        """
        if not self.messages:
            return 0
        resp = self.client.messages.count_tokens(
            model=MODEL,
            system=SYSTEM_PROMPT,
            messages=self.messages,
        )
        return resp.input_tokens

    def _trim_to_budget(self) -> None:
        """Drop oldest user/assistant PAIRS until under budget.

        We always keep whole turns and never let the list start on an assistant
        message (the API requires the first message to be 'user').
        """
        while self._estimate_tokens() > TOKEN_BUDGET and len(self.messages) > 2:
            # Remove the two oldest messages (one user + its assistant reply).
            dropped = self.messages[:2]
            self.messages = self.messages[2:]
            print(f"   [trimmed {len(dropped)} old message(s) to fit the window]")

    def send(self, user_text: str) -> str:
        self.messages.append({"role": "user", "content": user_text})
        self._trim_to_budget()

        response = self.client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=self.messages,
        )
        answer = "".join(b.text for b in response.content if b.type == "text")

        # IMPORTANT: append the assistant reply too, or the model "forgets" what
        # it just said next turn.
        self.messages.append({"role": "assistant", "content": answer})
        return answer

    def reset(self) -> None:
        self.messages.clear()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    convo = Conversation(anthropic.Anthropic())
    print("Chat with memory. Commands: /reset, /tokens, quit\n")

    while True:
        try:
            text = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return

        if text.lower() in {"quit", "exit", "q"}:
            return
        if text == "/reset":
            convo.reset()
            print("   [history cleared]\n")
            continue
        if text == "/tokens":
            print(f"   [history ≈ {convo._estimate_tokens()} input tokens]\n")
            continue
        if not text:
            continue

        answer = convo.send(text)
        print(f"\nclaude > {answer}\n")


if __name__ == "__main__":
    main()
