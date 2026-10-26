"""
Project 41 — Framework bake-off: same task, three stacks.

ONE task — "research a topic and write a short cited brief" — implemented in
LangGraph, CrewAI, and AutoGen. We run each on the same input and record
quality (LLM-judge), latency, and a rough cost proxy (tokens where available).
The deep-learning centerpiece: understand each framework by building the SAME
thing in all of them.

Each implementation lives in its own module (impl_*.py) so you can read them side
by side. main.py runs the comparison.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py "the basics of how vaccines work"
"""

import os
import sys
import time

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

from impl_langgraph import run as run_langgraph
from impl_crewai import run as run_crewai
from impl_autogen import run as run_autogen

JUDGE_MODEL = "claude-opus-5-5"


class Score(BaseModel):
    score: int   # 1-10
    reason: str


def judge(client, topic: str, brief: str) -> int:
    resp = client.messages.create(
        model=JUDGE_MODEL, max_tokens=200,
        system="Grade the brief 1-10 for accuracy, clarity, and completeness. JSON.",
        messages=[{"role": "user", "content": f"TOPIC: {topic}\n\nBRIEF:\n{brief}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Score.model_json_schema()}},
    )
    return Score.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).score


def time_it(fn, topic: str):
    t0 = time.time()
    try:
        out = fn(topic)
    except Exception as e:
        return f"[ERROR: {e}]", round(time.time() - t0, 1)
    return out, round(time.time() - t0, 1)


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    topic = sys.argv[1] if len(sys.argv) > 1 else "summarize the on-call and deployment policy"
    print(f"Bake-off topic: {topic!r}\n(holding model + task constant across stacks)\n")

    impls = [("LangGraph", run_langgraph), ("CrewAI", run_crewai), ("AutoGen", run_autogen)]
    rows = []
    for name, fn in impls:
        print(f"--- running {name} ---")
        brief, secs = time_it(fn, topic)
        quality = judge(client, topic, brief) if not brief.startswith("[ERROR") else 0
        rows.append((name, quality, secs, brief))
        print(f"    quality={quality}/10  latency={secs}s\n")

    print(f"{'framework':<12}{'quality':<10}{'latency':<10}")
    print("-" * 32)
    for name, q, s, _ in rows:
        print(f"{name:<12}{q:<10}{s:<10}")
    print("\nThere is no single winner — weigh quality vs latency vs how much code "
          "each took to write. Write your own one-page 'when to use which'.")


if __name__ == "__main__":
    main()
