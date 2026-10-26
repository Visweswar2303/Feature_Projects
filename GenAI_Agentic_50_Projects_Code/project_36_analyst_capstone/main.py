"""
Project 36 — Capstone: an autonomous multi-agent analyst.

Combines the whole tier into one graph:
  - parallel researchers gather angles on a question (fan-out, Project 32)
  - an analyst synthesizes findings
  - a human-in-the-loop approval gate before finalizing (Project 31)
  - checkpointing so the paused run can resume (Project 30)
  - a writer produces the final report
  - a token/latency trace (Project 35) and a step budget

Takes a business question -> produces a human-approved report.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import operator
import os
import sys
import time
from typing import Annotated, TypedDict

import anthropic
from dotenv import load_dotenv
from langgraph.checkpoint.memory import MemorySaver
from langgraph.constants import Send
from langgraph.graph import END, START, StateGraph

ANALYST_MODEL = "claude-opus-5-5"
WORKER_MODEL = "claude-haiku-5-5"
client = anthropic.Anthropic()

# The angles our parallel researchers investigate.
ANGLES = ["market demand", "competition", "risks", "costs"]


def ask(model: str, system: str, user: str, max_tokens: int = 400):
    resp = client.messages.create(
        model=model, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text"), resp.usage


class State(TypedDict):
    question: str
    findings: Annotated[list[str], operator.add]
    analysis: str
    report: str
    trace: Annotated[list[dict], operator.add]


class WorkerState(TypedDict):
    question: str
    angle: str


def fan_out(state: State):
    print(f"   [fan-out] {len(ANGLES)} parallel researchers")
    return [Send("research", {"question": state["question"], "angle": a}) for a in ANGLES]


def research(s: WorkerState) -> dict:
    t0 = time.time()
    text, usage = ask(WORKER_MODEL,
                      f"Research the '{s['angle']}' angle. 2-3 concise bullet points.",
                      s["question"])
    return {"findings": [f"### {s['angle']}\n{text}"],
            "trace": [{"node": f"research:{s['angle']}",
                       "latency_s": round(time.time() - t0, 2),
                       "out_tokens": usage.output_tokens}]}


def analyze(state: State) -> dict:
    t0 = time.time()
    joined = "\n\n".join(state["findings"])
    text, usage = ask(ANALYST_MODEL,
                      "Synthesize the research into a clear analysis with a recommendation.",
                      f"QUESTION: {state['question']}\n\nFINDINGS:\n{joined}", 600)
    return {"analysis": text,
            "trace": [{"node": "analyze", "latency_s": round(time.time() - t0, 2),
                       "out_tokens": usage.output_tokens}]}


def write_report(state: State) -> dict:
    t0 = time.time()
    text, usage = ask(ANALYST_MODEL,
                      "Turn the approved analysis into a tidy executive report.",
                      state["analysis"], 700)
    return {"report": text,
            "trace": [{"node": "write", "latency_s": round(time.time() - t0, 2),
                       "out_tokens": usage.output_tokens}]}


def build_graph(saver):
    g = StateGraph(State)
    g.add_node("research", research)
    g.add_node("analyze", analyze)
    g.add_node("write_report", write_report)
    g.add_conditional_edges(START, fan_out, ["research"])
    g.add_edge("research", "analyze")
    g.add_edge("analyze", "write_report")
    g.add_edge("write_report", END)
    # Pause after analysis so a human can approve before the report is written.
    return g.compile(checkpointer=saver, interrupt_before=["write_report"])


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph(MemorySaver())
    print("Autonomous multi-agent analyst (parallel research + HITL + report).")
    print("Try: 'Should we launch a freemium tier for our note-taking app?'\n")

    run = 0
    while True:
        try:
            q = input("question > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if q.lower() in {"quit", "exit", "q"}:
            return
        if not q:
            continue

        run += 1
        config = {"configurable": {"thread_id": f"analysis-{run}"}}

        # Run to the interrupt (after analyze, before write_report).
        graph.invoke({"question": q, "findings": [], "trace": []}, config)
        snap = graph.get_state(config)
        print(f"\n--- DRAFT ANALYSIS ---\n{snap.values['analysis']}\n----------------------")

        if not input("Approve and write the report? (y/n) ").strip().lower().startswith("y"):
            print("   [rejected — stopping]\n")
            continue

        result = graph.invoke(None, config)  # resume -> write_report
        print(f"\n=== FINAL REPORT ===\n{result['report']}\n====================")
        total = sum(r.get("out_tokens", 0) for r in result["trace"])
        print(f"(nodes run: {len(result['trace'])}, total out tokens: {total})\n")


if __name__ == "__main__":
    main()
