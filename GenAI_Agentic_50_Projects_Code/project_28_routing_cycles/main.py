"""
Project 28 — Conditional routing + cycles.

Branching (route on state) and loops (retry until a condition). This is the
control flow that makes graphs more powerful than linear chains.

Example: a "quality loop" that generates a tagline, scores it, and retries until
the score passes a threshold or we hit a max-steps guard.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
from typing import TypedDict

import anthropic
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

MODEL = "claude-opus-5-5"
THRESHOLD = 8
MAX_STEPS = 4
client = anthropic.Anthropic()


class Judged(BaseModel):
    score: int   # 1-10
    feedback: str


class State(TypedDict):
    brief: str
    tagline: str
    score: int
    feedback: str
    steps: int


def generate(state: State) -> dict:
    hint = f"\nPrevious attempt scored {state.get('score', 0)}/10: {state.get('feedback','')}" \
        if state.get("tagline") else ""
    resp = client.messages.create(
        model=MODEL, max_tokens=120,
        system="Write ONE punchy marketing tagline (<= 10 words). Output only the tagline.",
        messages=[{"role": "user", "content": f"BRIEF: {state['brief']}{hint}"}],
    )
    tagline = "".join(b.text for b in resp.content if b.type == "text").strip()
    return {"tagline": tagline, "steps": state.get("steps", 0) + 1}


def judge(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=150,
        system="Score the tagline 1-10 for the brief and give one line of feedback. JSON.",
        messages=[{"role": "user",
                   "content": f"BRIEF: {state['brief']}\nTAGLINE: {state['tagline']}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Judged.model_json_schema()}},
    )
    j = Judged.model_validate_json("".join(b.text for b in resp.content if b.type == "text"))
    print(f"   step {state['steps']}: '{state['tagline']}' -> {j.score}/10")
    return {"score": j.score, "feedback": j.feedback}


def route(state: State) -> str:
    """3-way-ish branch: pass -> done, else retry if steps left, else give up."""
    if state["score"] >= THRESHOLD:
        return "pass"
    if state["steps"] >= MAX_STEPS:
        return "give_up"
    return "retry"


def build_graph():
    g = StateGraph(State)
    g.add_node("generate", generate)
    g.add_node("judge", judge)
    g.add_edge(START, "generate")
    g.add_edge("generate", "judge")
    # Conditional edge forms both the branch AND the cycle (judge -> generate).
    g.add_conditional_edges("judge", route,
                            {"retry": "generate", "pass": END, "give_up": END})
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Quality loop (generate -> judge -> retry until good or max steps).")
    print("Try: 'eco-friendly running shoes for city commuters'\n")
    while True:
        try:
            brief = input("brief > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if brief.lower() in {"quit", "exit", "q"}:
            return
        if not brief:
            continue
        out = graph.invoke({"brief": brief, "steps": 0})
        verdict = "PASSED" if out["score"] >= THRESHOLD else "gave up (max steps)"
        print(f"\nFINAL ({verdict}): {out['tagline']}  [{out['score']}/10]\n")


if __name__ == "__main__":
    main()
