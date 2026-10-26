"""
Project 34 — Debate / critic-generator multi-agent.

Two agents with opposing roles improve an answer through adversarial
collaboration: a PROPOSER answers, a SKEPTIC attacks the answer, the proposer
revises, and a JUDGE decides whether they've converged. Bounded rounds.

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
MAX_ROUNDS = 3
client = anthropic.Anthropic()


def ask(system: str, user: str, max_tokens: int = 500) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


class Verdict(BaseModel):
    converged: bool
    reason: str


class State(TypedDict):
    question: str
    answer: str
    critique: str
    round: int
    converged: bool


def propose(state: State) -> dict:
    if state.get("answer"):
        prompt = (f"QUESTION: {state['question']}\nYOUR PRIOR ANSWER:\n{state['answer']}\n"
                  f"SKEPTIC'S CRITIQUE:\n{state['critique']}\nRevise to address it.")
    else:
        prompt = state["question"]
    ans = ask("You are the Proposer. Give the best, well-reasoned answer.", prompt)
    print(f"   [proposer r{state.get('round',0)+1}] answered")
    return {"answer": ans, "round": state.get("round", 0) + 1}


def criticize(state: State) -> dict:
    crit = ask(
        "You are a sharp Skeptic. Find real flaws, missing cases, or errors in the "
        "answer. Be specific. If it is genuinely solid, say so briefly.",
        f"QUESTION: {state['question']}\nANSWER:\n{state['answer']}",
    )
    print(f"   [skeptic r{state['round']}] critiqued")
    return {"critique": crit}


def judge(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=200,
        system="Decide if the answer is now solid and the critique no longer finds "
               "substantive flaws. JSON: converged (bool), reason.",
        messages=[{"role": "user",
                   "content": f"ANSWER:\n{state['answer']}\n\nCRITIQUE:\n{state['critique']}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Verdict.model_json_schema()}},
    )
    v = Verdict.model_validate_json("".join(b.text for b in resp.content if b.type == "text"))
    print(f"   [judge] converged={v.converged} ({v.reason[:60]}...)")
    return {"converged": v.converged}


def route(state: State) -> str:
    if state["converged"] or state["round"] >= MAX_ROUNDS:
        return END
    return "propose"


def build_graph():
    g = StateGraph(State)
    g.add_node("propose", propose)
    g.add_node("criticize", criticize)
    g.add_node("judge", judge)
    g.add_edge(START, "propose")
    g.add_edge("propose", "criticize")
    g.add_edge("criticize", "judge")
    g.add_conditional_edges("judge", route, {"propose": "propose", END: END})
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Debate agent (proposer vs skeptic, judged to convergence).")
    print("Try: 'Is it always better to use microservices over a monolith?'\n")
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
        out = graph.invoke({"question": q, "round": 0})
        print(f"\nFINAL ANSWER (after {out['round']} round(s)):\n{out['answer']}\n")


if __name__ == "__main__":
    main()
