"""
Project 33 — Subgraphs & hierarchical teams.

Compose graphs within graphs. A top-level supervisor delegates to two TEAMS, and
each team is itself a small supervised subgraph. This scales multi-agent systems
without one giant flat graph — each team is testable on its own.

Structure:
    TOP ─┬─ research_team  (a compiled subgraph: gather -> condense)
         └─ writing_team   (a compiled subgraph: draft -> polish)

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

MODEL = "claude-opus-5-5"
WORKER = "claude-haiku-5-5"
client = anthropic.Anthropic()


def ask(model: str, system: str, user: str, max_tokens: int = 400) -> str:
    resp = client.messages.create(
        model=model, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


# ── Shared top-level state ────────────────────────────────────────────
class State(TypedDict):
    topic: str
    research: str
    article: str


# ── Research team subgraph (its own mini-pipeline) ────────────────────
class ResearchState(TypedDict):
    topic: str
    raw: str
    research: str


def rt_gather(s: ResearchState) -> dict:
    return {"raw": ask(WORKER, "List 5 key facts about the topic.", s["topic"])}


def rt_condense(s: ResearchState) -> dict:
    return {"research": ask(MODEL, "Condense these facts into tight bullet points.", s["raw"])}


def build_research_team():
    g = StateGraph(ResearchState)
    g.add_node("gather", rt_gather)
    g.add_node("condense", rt_condense)
    g.add_edge(START, "gather")
    g.add_edge("gather", "condense")
    g.add_edge("condense", END)
    return g.compile()


# ── Writing team subgraph ─────────────────────────────────────────────
class WritingState(TypedDict):
    research: str
    draft: str
    article: str


def wt_draft(s: WritingState) -> dict:
    return {"draft": ask(WORKER, "Write a short article from these notes.", s["research"])}


def wt_polish(s: WritingState) -> dict:
    return {"article": ask(MODEL, "Polish this article for clarity and flow.", s["draft"])}


def build_writing_team():
    g = StateGraph(WritingState)
    g.add_node("draft", wt_draft)
    g.add_node("polish", wt_polish)
    g.add_edge(START, "draft")
    g.add_edge("draft", "polish")
    g.add_edge("polish", END)
    return g.compile()


# ── Top-level graph embeds the two subgraphs as nodes ─────────────────
def research_node(state: State) -> dict:
    print("   [research team running]")
    out = build_research_team().invoke({"topic": state["topic"]})
    return {"research": out["research"]}


def writing_node(state: State) -> dict:
    print("   [writing team running]")
    out = build_writing_team().invoke({"research": state["research"]})
    return {"article": out["article"]}


def build_top():
    g = StateGraph(State)
    g.add_node("research_team", research_node)
    g.add_node("writing_team", writing_node)
    g.add_edge(START, "research_team")
    g.add_edge("research_team", "writing_team")
    g.add_edge("writing_team", END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    top = build_top()
    print("Hierarchical teams (research team subgraph -> writing team subgraph).")
    print("Try: 'the benefits of interval training'\n")
    while True:
        try:
            topic = input("topic > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if topic.lower() in {"quit", "exit", "q"}:
            return
        if not topic:
            continue
        out = top.invoke({"topic": topic})
        print(f"\nARTICLE >\n{out['article']}\n")


if __name__ == "__main__":
    main()
