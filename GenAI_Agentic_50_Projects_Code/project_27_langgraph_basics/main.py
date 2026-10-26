"""
Project 27 — LangGraph fundamentals: state, nodes, edges, reducers.

A simple DETERMINISTIC graph (intake -> process -> format) with typed shared
state. No multi-agent yet — just the machinery you'll build everything on.

Key idea: each node returns a PARTIAL state update (a dict), not the whole state.
A list field with a reducer (here `log`) APPENDS instead of overwriting.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import operator
import os
import sys
from typing import Annotated, TypedDict

import anthropic
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph

MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()


class State(TypedDict):
    raw: str
    cleaned: str
    result: str
    # Annotated[..., operator.add] makes `log` a REDUCER field: node updates are
    # concatenated (list + list) instead of replacing the previous value.
    log: Annotated[list[str], operator.add]


def intake(state: State) -> dict:
    cleaned = " ".join(state["raw"].split()).strip()
    return {"cleaned": cleaned, "log": ["intake: normalized whitespace"]}


def process(state: State) -> dict:
    # Call the model on the cleaned text.
    resp = client.messages.create(
        model=MODEL, max_tokens=200,
        system="Summarize the user's text in one sentence.",
        messages=[{"role": "user", "content": state["cleaned"]}],
    )
    summary = "".join(b.text for b in resp.content if b.type == "text")
    return {"result": summary, "log": ["process: summarized"]}


def format_node(state: State) -> dict:
    formatted = f"SUMMARY: {state['result']}"
    return {"result": formatted, "log": ["format: wrapped output"]}


def build_graph():
    g = StateGraph(State)
    g.add_node("intake", intake)
    g.add_node("process", process)
    g.add_node("format", format_node)
    g.add_edge(START, "intake")
    g.add_edge("intake", "process")
    g.add_edge("process", "format")
    g.add_edge("format", END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("LangGraph fundamentals. Enter text to run through the graph, or 'quit'.\n")
    while True:
        try:
            text = input("text > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if text.lower() in {"quit", "exit", "q"}:
            return
        if not text:
            continue
        out = graph.invoke({"raw": text, "log": []})
        print(f"\n{out['result']}")
        print("   state.log (reducer appended each node's entry):")
        for line in out["log"]:
            print(f"     - {line}")
        print()


if __name__ == "__main__":
    main()
