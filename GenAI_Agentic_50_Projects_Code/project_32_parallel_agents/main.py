"""
Project 32 — Parallel agents + map-reduce (fan-out / fan-in).

Run several agents CONCURRENTLY over sub-tasks, then merge. Here: summarize N
documents in parallel, then synthesize one overview. Uses LangGraph's Send API to
dynamically fan out one worker per document, and a reducer to safely collect the
results.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import operator
import os
import pathlib
import sys
from typing import Annotated, TypedDict

import anthropic
from dotenv import load_dotenv
from langgraph.constants import Send
from langgraph.graph import END, START, StateGraph

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks

MODEL = "claude-haiku-5-5"       # cheap/fast per-doc summaries
SYNTH_MODEL = "claude-opus-5-5"  # stronger synthesis
client = anthropic.Anthropic()

# Real DevOps content (service catalog, policies, FAQ, runbooks) chunked for RAG.
DOCS = [c["text"] for c in load_chunks()][:6]


class OverallState(TypedDict):
    docs: list[str]
    # Reducer: parallel workers each append their summary. Without operator.add
    # here, concurrent writes would clobber each other.
    summaries: Annotated[list[str], operator.add]
    overview: str


class WorkerState(TypedDict):
    doc: str


def fan_out(state: OverallState):
    """Return a list of Send() objects — one worker invocation per document."""
    print(f"   [fan-out] dispatching {len(state['docs'])} parallel workers")
    return [Send("summarize", {"doc": d}) for d in state["docs"]]


def summarize(state: WorkerState) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=120,
        system="Summarize the text in one short sentence.",
        messages=[{"role": "user", "content": state["doc"]}],
    )
    s = "".join(b.text for b in resp.content if b.type == "text").strip()
    return {"summaries": [s]}


def synthesize(state: OverallState) -> dict:
    joined = "\n".join(f"- {s}" for s in state["summaries"])
    resp = client.messages.create(
        model=SYNTH_MODEL, max_tokens=400,
        system="Synthesize these points into a 3-sentence executive overview of the DevOps docs.",
        messages=[{"role": "user", "content": joined}],
    )
    return {"overview": "".join(b.text for b in resp.content if b.type == "text")}


def build_graph():
    g = StateGraph(OverallState)
    g.add_node("summarize", summarize)
    g.add_node("synthesize", synthesize)
    # Conditional edge from START whose function returns Send() objects => fan-out.
    g.add_conditional_edges(START, fan_out, ["summarize"])
    g.add_edge("summarize", "synthesize")   # fan-in: all workers feed synthesize
    g.add_edge("synthesize", END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Map-reduce: summarize docs in parallel, then synthesize.\n")
    out = graph.invoke({"docs": DOCS, "summaries": []})
    print("Per-doc summaries:")
    for s in out["summaries"]:
        print(f"   - {s}")
    print(f"\nOVERVIEW:\n{out['overview']}\n")


if __name__ == "__main__":
    main()
