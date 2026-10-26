"""
Project 35 — Streaming + observability for multi-agent graphs.

Stream intermediate steps from every node and trace the whole run, so you can
SEE which agent did what. Essential before anyone trusts a multi-agent system.

Two things shown:
  1. graph.stream(..., stream_mode="updates") -> per-node updates live.
  2. Lightweight tracing: each node records name, latency, and token usage.
     (If you set LANGSMITH_API_KEY + LANGSMITH_TRACING=true, LangGraph also sends
      full traces to LangSmith automatically — no code change needed.)

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
import time
from typing import Annotated, TypedDict
import operator

import anthropic
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph

MODEL = "claude-haiku-5-5"
client = anthropic.Anthropic()


class State(TypedDict):
    topic: str
    outline: str
    draft: str
    polished: str
    trace: Annotated[list[dict], operator.add]


def _traced(name: str, fn):
    """Wrap a node to record latency + token usage into state['trace']."""
    def node(state: State) -> dict:
        t0 = time.time()
        updates, usage = fn(state)
        updates["trace"] = [{
            "node": name,
            "latency_s": round(time.time() - t0, 2),
            "in_tokens": usage.input_tokens,
            "out_tokens": usage.output_tokens,
        }]
        return updates
    return node


def _call(system: str, user: str):
    resp = client.messages.create(
        model=MODEL, max_tokens=400, system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.usage


def outline_fn(s: State):
    text, usage = _call("Give a 3-bullet outline for the topic.", s["topic"])
    return {"outline": text}, usage


def draft_fn(s: State):
    text, usage = _call("Write a short draft from this outline.", s["outline"])
    return {"draft": text}, usage


def polish_fn(s: State):
    text, usage = _call("Polish this draft.", s["draft"])
    return {"polished": text}, usage


def build_graph():
    g = StateGraph(State)
    g.add_node("outline", _traced("outline", outline_fn))
    g.add_node("draft", _traced("draft", draft_fn))
    g.add_node("polish", _traced("polish", polish_fn))
    g.add_edge(START, "outline")
    g.add_edge("outline", "draft")
    g.add_edge("draft", "polish")
    g.add_edge("polish", END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    topic = "why sleep matters for athletes"
    print(f"Streaming a 3-node graph for topic: {topic!r}\n")

    final_state = None
    # stream_mode="updates" yields {node_name: update_dict} as each node finishes.
    for chunk in graph.stream({"topic": topic, "trace": []}, stream_mode="updates"):
        for node_name, update in chunk.items():
            print(f"   >> node '{node_name}' finished")
        final_state = chunk

    # Re-run invoke to collect the full trace cleanly for the report.
    result = graph.invoke({"topic": topic, "trace": []})
    print("\n--- OBSERVABILITY REPORT ---")
    total_in = total_out = total_t = 0
    for row in result["trace"]:
        print(f"   {row['node']:<9} {row['latency_s']:>5}s  "
              f"in={row['in_tokens']:<5} out={row['out_tokens']:<5}")
        total_in += row["in_tokens"]
        total_out += row["out_tokens"]
        total_t += row["latency_s"]
    print(f"   {'TOTAL':<9} {round(total_t,2):>5}s  in={total_in} out={total_out}")
    slowest = max(result["trace"], key=lambda r: r["latency_s"])
    print(f"   slowest node: {slowest['node']}")
    print("\n(Set LANGSMITH_TRACING=true + LANGSMITH_API_KEY for full hosted traces.)\n")


if __name__ == "__main__":
    main()
