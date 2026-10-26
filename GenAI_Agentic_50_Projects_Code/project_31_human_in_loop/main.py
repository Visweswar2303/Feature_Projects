"""
Project 31 — Human-in-the-loop approvals.

Interrupt the graph BEFORE a risky action (here: "send email"), wait for human
approval/edit/reject, then continue. Combines interrupts (this project) with a
checkpointer (Project 30) — the two together give controllable autonomy.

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
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()


class State(TypedDict):
    request: str
    draft: str
    sent: bool


def draft_email(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=400,
        system="Draft a short, professional email for the request. Output only the email.",
        messages=[{"role": "user", "content": state["request"]}],
    )
    return {"draft": "".join(b.text for b in resp.content if b.type == "text")}


def send_email(state: State) -> dict:
    # The "risky" action. In reality this would hit an email API.
    print("\n>>> SENDING EMAIL <<<")
    print(state["draft"])
    print(">>> (pretend it went out) <<<\n")
    return {"sent": True}


def build_graph(saver):
    g = StateGraph(State)
    g.add_node("draft_email", draft_email)
    g.add_node("send_email", send_email)
    g.add_edge(START, "draft_email")
    g.add_edge("draft_email", "send_email")
    g.add_edge("send_email", END)
    # interrupt_before pauses the graph right before send_email runs.
    return g.compile(checkpointer=saver, interrupt_before=["send_email"])


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    saver = MemorySaver()
    graph = build_graph(saver)
    print("HITL email agent. It drafts, PAUSES for your approval, then sends.\n")

    thread = 0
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

        thread += 1
        config = {"configurable": {"thread_id": f"email-{thread}"}}

        # Run until the interrupt (before send_email).
        graph.invoke({"request": req, "sent": False}, config)
        snapshot = graph.get_state(config)
        draft = snapshot.values["draft"]

        print(f"\n--- PROPOSED EMAIL ---\n{draft}\n----------------------")
        choice = input("approve / edit / reject ? ").strip().lower()

        if choice.startswith("r"):
            print("   [rejected — not sent]\n")
            continue
        if choice.startswith("e"):
            print("Enter the revised email (end with an empty line):")
            lines = []
            while True:
                ln = input()
                if ln == "":
                    break
                lines.append(ln)
            # Edit the persisted state before resuming.
            graph.update_state(config, {"draft": "\n".join(lines)})

        # Resume: passing None continues from the interrupt point.
        graph.invoke(None, config)


if __name__ == "__main__":
    main()
