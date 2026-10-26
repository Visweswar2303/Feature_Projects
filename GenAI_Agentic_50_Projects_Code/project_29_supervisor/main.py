"""
Project 29 — Supervisor pattern: a router agent delegating to workers.

The foundational multi-agent topology. A SUPERVISOR decides which worker agent
(researcher, coder, writer) handles each step and when the task is complete.
Workers write results to shared state; the supervisor reads them and decides
what's next — or to finish.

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
from pydantic import BaseModel

MODEL = "claude-opus-5-5"
WORKER_MODEL = "claude-haiku-5-5"   # cheaper for worker steps
MAX_STEPS = 6
client = anthropic.Anthropic()

WORKERS = ["researcher", "writer", "reviewer"]


class Decision(BaseModel):
    next: str          # one of WORKERS or 'FINISH'
    instruction: str   # what the chosen worker should do


class State(TypedDict):
    task: str
    scratch: Annotated[list[str], operator.add]   # worker outputs accumulate here
    steps: int
    final: str


def supervisor(state: State) -> dict:
    done_work = "\n".join(state["scratch"]) or "(nothing yet)"
    resp = client.messages.create(
        model=MODEL, max_tokens=250,
        system=(f"You are a supervisor coordinating workers {WORKERS}. "
                "Decide the NEXT worker and give a one-line instruction, or choose "
                "'FINISH' when the task is complete. Don't repeat finished work. "
                "JSON: next, instruction."),
        messages=[{"role": "user",
                   "content": f"TASK: {state['task']}\n\nWORK SO FAR:\n{done_work}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Decision.model_json_schema()}},
    )
    d = Decision.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text"))
    print(f"   [supervisor] -> {d.next}: {d.instruction}")
    # Stash the decision in scratch so the worker node can read the instruction.
    return {"scratch": [f"__DECISION__ {d.next} :: {d.instruction}"],
            "steps": state.get("steps", 0) + 1}


def _latest_instruction(state: State) -> str:
    for line in reversed(state["scratch"]):
        if line.startswith("__DECISION__"):
            return line.split("::", 1)[1].strip()
    return state["task"]


def make_worker(role: str):
    def worker(state: State) -> dict:
        instruction = _latest_instruction(state)
        resp = client.messages.create(
            model=WORKER_MODEL, max_tokens=500,
            system=f"You are the {role}. Do exactly the instruction, concisely.",
            messages=[{"role": "user",
                       "content": f"TASK CONTEXT: {state['task']}\nINSTRUCTION: {instruction}"}],
        )
        out = "".join(b.text for b in resp.content if b.type == "text")
        print(f"   [{role}] done")
        return {"scratch": [f"{role}: {out}"]}
    return worker


def finish(state: State) -> dict:
    body = "\n".join(l for l in state["scratch"] if not l.startswith("__DECISION__"))
    resp = client.messages.create(
        model=MODEL, max_tokens=600,
        system="Produce the final deliverable from the collected work.",
        messages=[{"role": "user", "content": f"TASK: {state['task']}\n\nWORK:\n{body}"}],
    )
    return {"final": "".join(b.text for b in resp.content if b.type == "text")}


def route(state: State) -> str:
    if state["steps"] >= MAX_STEPS:
        return "finish"
    for line in reversed(state["scratch"]):
        if line.startswith("__DECISION__"):
            nxt = line.split("::", 1)[0].replace("__DECISION__", "").strip()
            return "finish" if nxt == "FINISH" else nxt
    return "finish"


def build_graph():
    g = StateGraph(State)
    g.add_node("supervisor", supervisor)
    for role in WORKERS:
        g.add_node(role, make_worker(role))
    g.add_node("finish", finish)
    g.add_edge(START, "supervisor")
    routes = {r: r for r in WORKERS} | {"finish": "finish"}
    g.add_conditional_edges("supervisor", route, routes)
    for role in WORKERS:
        g.add_edge(role, "supervisor")   # workers report back to supervisor
    g.add_edge("finish", END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Supervisor multi-agent (researcher / writer / reviewer).")
    print("Try: 'Write a short blog intro about why unit tests matter.'\n")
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
        out = graph.invoke({"task": task, "scratch": [], "steps": 0})
        print(f"\nFINAL >\n{out['final']}\n")


if __name__ == "__main__":
    main()
