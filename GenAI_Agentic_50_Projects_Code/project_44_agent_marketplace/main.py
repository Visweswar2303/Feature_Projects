"""
Project 44 — Capstone: a cross-framework agent marketplace.

A router dispatches each request to the best specialized agent — one built in
LangGraph, one in CrewAI, one in a plain Claude loop — all behind ONE unified
interface. Proves you can mix frameworks pragmatically (real orgs end up
heterogeneous).

Unified contract: every agent implements `run(request: str) -> str`.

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
client = anthropic.Anthropic()


# ── Agent 1: plain Claude loop (coding helper) ────────────────────────
def coding_agent(request: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=700,
        system="You are a senior engineer. Answer coding questions with short code.",
        messages=[{"role": "user", "content": request}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


# ── Agent 2: LangGraph research pipeline ──────────────────────────────
def research_agent(request: str) -> str:
    import operator
    from typing import Annotated, TypedDict
    from langgraph.graph import END, START, StateGraph

    class S(TypedDict):
        q: str
        facts: str
        out: str
        log: Annotated[list, operator.add]

    def _ask(system, user):
        r = client.messages.create(model=MODEL, max_tokens=500, system=system,
                                   messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in r.content if b.type == "text")

    def gather(s): return {"facts": _ask("List key facts.", s["q"]), "log": ["g"]}
    def synth(s): return {"out": _ask("Summarize with citations.", s["facts"]), "log": ["s"]}

    g = StateGraph(S)
    g.add_node("gather", gather); g.add_node("synth", synth)
    g.add_edge(START, "gather"); g.add_edge("gather", "synth"); g.add_edge("synth", END)
    return g.compile().invoke({"q": request, "log": []})["out"]


# ── Agent 3: CrewAI content crew ──────────────────────────────────────
def content_agent(request: str) -> str:
    from crewai import Agent, Crew, Process, Task
    llm = "anthropic/claude-opus-5-5"
    writer = Agent(role="Copywriter", goal="Write engaging marketing copy",
                   backstory="A punchy brand writer.", llm=llm, verbose=False)
    task = Task(description=f"Write marketing copy for: {request}",
                expected_output="Short, punchy copy.", agent=writer)
    crew = Crew(agents=[writer], tasks=[task], process=Process.sequential, verbose=False)
    return str(crew.kickoff())


REGISTRY = {
    "coding": ("plain Claude loop", coding_agent),
    "research": ("LangGraph pipeline", research_agent),
    "content": ("CrewAI crew", content_agent),
}


class Route(BaseModel):
    category: str   # 'coding' | 'research' | 'content'


def route(request: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=60,
        system=("Classify the request into exactly one: 'coding' (programming help), "
                "'research' (factual explanation), or 'content' (marketing/creative "
                "writing). JSON: category."),
        messages=[{"role": "user", "content": request}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Route.model_json_schema()}},
    )
    cat = Route.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).category
    return cat if cat in REGISTRY else "research"


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    print("Cross-framework agent marketplace. One endpoint routes to the right agent.")
    print("coding:   'how do I reverse a linked list in Python?'")
    print("research: 'explain how mRNA vaccines work'")
    print("content:  'tagline for an eco water bottle'\n")
    while True:
        try:
            req = input("request > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if req.lower() in {"quit", "exit", "q"}:
            return
        if not req:
            continue
        cat = route(req)
        label, fn = REGISTRY[cat]
        print(f"   [routed to '{cat}' — {label}]")
        try:
            out = fn(req)
        except Exception as e:
            out = f"[{cat} agent error: {e}]"
        print(f"\n{out}\n")


if __name__ == "__main__":
    main()
