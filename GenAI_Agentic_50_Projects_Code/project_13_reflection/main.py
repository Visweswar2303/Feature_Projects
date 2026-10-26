"""
Project 13 — Reflection agent: self-critique then revise.

A quality loop. The agent drafts, critiques its own draft against an explicit
rubric (producing a pass/fail + issues), and revises if it failed — bounded by a
max number of rounds. Your first agentic quality loop; it returns as a graph
cycle in Tier 4.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

MODEL = "claude-opus-5-5"
MAX_ROUNDS = 3

# An EXPLICIT rubric is what makes critique useful. Vague rubric -> vague critique.
RUBRIC = """
1. Correctness: no factual or logical errors.
2. Completeness: fully answers every part of the request.
3. Clarity: well-structured, no rambling.
4. Concision: no filler; under ~200 words unless necessary.
"""


class Critique(BaseModel):
    passed: bool
    issues: list[str]


def draft(client, task: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=800,
        system="You are a skilled writer. Produce a first draft.",
        messages=[{"role": "user", "content": task}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def critique(client, task: str, text: str) -> Critique:
    resp = client.messages.create(
        model=MODEL, max_tokens=600,
        system=f"You are a strict editor. Judge the draft against this rubric:\n{RUBRIC}",
        messages=[{
            "role": "user",
            "content": f"TASK:\n{task}\n\nDRAFT:\n{text}\n\nReturn JSON: passed + issues.",
        }],
        output_config={"format": {"type": "json_schema",
                                  "schema": Critique.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Critique.model_validate_json(raw)


def revise(client, task: str, text: str, issues: list[str]) -> str:
    joined = "\n".join(f"- {i}" for i in issues)
    resp = client.messages.create(
        model=MODEL, max_tokens=800,
        system="You are a skilled writer. Revise the draft to fix ALL listed issues.",
        messages=[{
            "role": "user",
            "content": f"TASK:\n{task}\n\nDRAFT:\n{text}\n\nISSUES TO FIX:\n{joined}",
        }],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def reflect(client, task: str) -> str:
    text = draft(client, task)
    print("   [round 0] drafted")
    for r in range(1, MAX_ROUNDS + 1):
        c = critique(client, task, text)
        if c.passed:
            print(f"   [round {r}] critique PASSED")
            return text
        print(f"   [round {r}] critique failed; issues: {c.issues}")
        text = revise(client, task, text, c.issues)
    print("   [stopped: hit MAX_ROUNDS — returning best effort]")
    return text


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    print("Reflection agent (draft -> critique -> revise). Give it a writing task.")
    print("Try: 'Write a 120-word pitch for a note-taking app for musicians.'\n")
    while True:
        try:
            task = input("task > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if task.lower() in {"quit", "exit", "q"}:
            return
        if not task:
            continue
        print(f"\nFINAL >\n{reflect(client, task)}\n")


if __name__ == "__main__":
    main()
