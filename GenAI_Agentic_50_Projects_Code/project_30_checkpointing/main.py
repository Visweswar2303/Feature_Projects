"""
Project 30 — Checkpointing + persistence (durable agents).

Add a checkpointer so a graph can pause, persist state, and RESUME later —
surviving crashes and enabling human-in-the-loop (Project 31). State is keyed by
a thread_id and saved to SQLite on disk.

Demo: a 3-step counter graph. Run it, interrupt with Ctrl-C partway (or let it
finish), then re-run with the SAME thread id and watch it resume from the last
checkpoint rather than restarting.

Run:
    pip install -r requirements.txt
    python main.py mythread
    python main.py mythread   # run again with same id -> resumes
"""

import sys
import time
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

DB_PATH = "checkpoints.sqlite"


class State(TypedDict):
    count: int
    done_steps: list[str]


def step_a(state: State) -> dict:
    time.sleep(0.3)
    print("   ran step_a")
    return {"count": state["count"] + 1, "done_steps": state["done_steps"] + ["a"]}


def step_b(state: State) -> dict:
    time.sleep(0.3)
    print("   ran step_b")
    return {"count": state["count"] + 1, "done_steps": state["done_steps"] + ["b"]}


def step_c(state: State) -> dict:
    time.sleep(0.3)
    print("   ran step_c")
    return {"count": state["count"] + 1, "done_steps": state["done_steps"] + ["c"]}


def main() -> None:
    thread_id = sys.argv[1] if len(sys.argv) > 1 else "demo"
    config = {"configurable": {"thread_id": thread_id}}

    # SqliteSaver persists each super-step to disk under the thread_id.
    with SqliteSaver.from_conn_string(DB_PATH) as saver:
        g = StateGraph(State)
        g.add_node("a", step_a)
        g.add_node("b", step_b)
        g.add_node("c", step_c)
        g.add_edge(START, "a")
        g.add_edge("a", "b")
        g.add_edge("b", "c")
        g.add_edge("c", END)
        graph = g.compile(checkpointer=saver)

        # If a checkpoint exists for this thread, its state is the starting point.
        existing = graph.get_state(config)
        if existing.values:
            print(f"[resuming thread '{thread_id}' from checkpoint: "
                  f"count={existing.values.get('count')}, "
                  f"done={existing.values.get('done_steps')}]")
        else:
            print(f"[fresh start for thread '{thread_id}']")

        # Passing None as input resumes; otherwise provide initial state.
        initial = None if existing.values else {"count": 0, "done_steps": []}
        result = graph.invoke(initial, config)

        print(f"\nFINAL state for '{thread_id}': count={result['count']}, "
              f"steps={result['done_steps']}")
        print("Tip: run again with the same thread id — it won't redo completed steps.\n")


if __name__ == "__main__":
    main()
