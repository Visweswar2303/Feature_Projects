"""
Project 5 — Prompt-engineering lab: zero-shot vs few-shot vs chain-of-thought.

Prompting becomes measurable instead of vibes. We run the SAME task (grade-school
math word problems with checkable answers) under three prompt strategies and
score accuracy + token cost for each. This is the eval mindset that returns as a
full system in Tier 6.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import re
import sys

import anthropic
from dotenv import load_dotenv

MODEL = "claude-opus-5-5"

# Small dataset with known answers so we can score automatically.
DATASET = [
    {"q": "A shop sells pens at 3 for $2. How much do 12 pens cost?", "a": 8},
    {"q": "Sam has 5 boxes with 7 apples each. He eats 4. How many left?", "a": 31},
    {"q": "A train goes 60 km/h for 2.5 hours. How far does it travel?", "a": 150},
    {"q": "If 20% of a number is 15, what is the number?", "a": 75},
    {"q": "Tickets cost $9 each. A group pays $108. How many tickets?", "a": 12},
]

# ── Three prompt strategies. We vary ONE thing: the instruction style. ──
STRATEGIES = {
    "zero_shot": (
        "Solve the problem. Reply with ONLY the final number on the last line, "
        "prefixed with 'ANSWER: '."
    ),
    "few_shot": (
        "Solve math word problems. Examples:\n"
        "Q: 2 bags of 4 marbles. Total? A: ANSWER: 8\n"
        "Q: 10 minus 3, times 2? A: ANSWER: 14\n"
        "Now reply with ONLY 'ANSWER: <number>' on the last line."
    ),
    "chain_of_thought": (
        "Solve step by step. Think through it, THEN on the last line write "
        "'ANSWER: <number>' with just the final number."
    ),
}

ANSWER_RE = re.compile(r"ANSWER:\s*(-?\d+(?:\.\d+)?)")


def ask(client: anthropic.Anthropic, system: str, question: str) -> tuple[float | None, int]:
    """Return (parsed_answer_or_None, output_tokens)."""
    resp = client.messages.create(
        model=MODEL,
        max_tokens=512,
        system=system,
        messages=[{"role": "user", "content": question}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    match = ANSWER_RE.search(text)
    value = float(match.group(1)) if match else None
    return value, resp.usage.output_tokens


def run_strategy(client, name: str, system: str) -> dict:
    correct = 0
    total_out_tokens = 0
    for row in DATASET:
        value, out_tokens = ask(client, system, row["q"])
        total_out_tokens += out_tokens
        if value is not None and abs(value - row["a"]) < 1e-6:
            correct += 1
    return {
        "strategy": name,
        "accuracy": correct / len(DATASET),
        "correct": correct,
        "n": len(DATASET),
        "out_tokens": total_out_tokens,
    }


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic()
    print(f"Running {len(STRATEGIES)} strategies on {len(DATASET)} problems...\n")

    results = [run_strategy(client, name, sys_p) for name, sys_p in STRATEGIES.items()]

    # Comparison table — the point of the whole project.
    print(f"{'strategy':<18}{'accuracy':<12}{'correct':<10}{'out_tokens':<12}")
    print("-" * 52)
    for r in results:
        print(
            f"{r['strategy']:<18}"
            f"{r['accuracy']*100:>6.0f}%     "
            f"{r['correct']}/{r['n']:<7}"
            f"{r['out_tokens']:<12}"
        )
    print(
        "\nRead it as a trade-off: CoT usually lifts accuracy but costs the most "
        "output tokens. Few-shot can match it cheaper on easy tasks."
    )


if __name__ == "__main__":
    main()
