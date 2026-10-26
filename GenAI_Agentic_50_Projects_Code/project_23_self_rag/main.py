r"""
Project 23 — Self-RAG: retrieve-on-demand + answer grounding check.

Two new decisions over Project 22:
  1. Decide WHETHER to retrieve at all (simple questions skip it).
  2. After answering, CHECK the answer is actually supported by the evidence;
     if not, loop back to retrieve more / rewrite. Bounded.

Graph:
    route -> (need retrieval?) --no--> direct_answer -> END
                              \--yes--> retrieve -> answer -> grounded?
                                         --yes--> END
                                         --no (and tries left)--> retrieve ...

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
from typing import TypedDict

import anthropic
import faiss
import numpy as np
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
MAX_TRIES = 2

# DevOps knowledge base (service catalog / policies / runbooks). Simple questions
# skip retrieval; fact questions retrieve from these chunks and verify grounding.
CORPUS = [c["text"] for c in load_chunks()]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(CORPUS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))


class YesNo(BaseModel):
    value: bool


class State(TypedDict):
    question: str
    need_retrieval: bool
    docs: list[str]
    answer: str
    grounded: bool
    tries: int
    k: int


def _yesno(system: str, user: str) -> bool:
    resp = client.messages.create(
        model=MODEL, max_tokens=80, system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"format": {"type": "json_schema",
                                  "schema": YesNo.model_json_schema()}},
    )
    return YesNo.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).value


def router(state: State) -> dict:
    need = _yesno(
        "Does answering this need looking up facts in a knowledge base? JSON: value(bool).",
        state["question"],
    )
    print(f"   [route] need_retrieval={need}")
    return {"need_retrieval": need, "tries": 0, "k": 1}


def direct_answer(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        messages=[{"role": "user", "content": state["question"]}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}


def retrieve(state: State) -> dict:
    k = min(state["k"], len(CORPUS))
    q = embedder.encode([state["question"]], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(q, dtype="float32"), k)
    docs = [CORPUS[i] for i in ids[0]]
    print(f"   [retrieve k={k}] {docs}")
    return {"docs": docs}


def answer(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        system="Answer using ONLY the context. If insufficient, say so.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {state['question']}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text"),
            "tries": state["tries"] + 1}


def check_grounded(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    grounded = _yesno(
        "Is the ANSWER fully supported by the CONTEXT? JSON: value(bool).",
        f"CONTEXT:\n{ctx}\n\nANSWER:\n{state['answer']}",
    )
    print(f"   [grounded] {grounded}")
    return {"grounded": grounded, "k": state["k"] + 1}


def route_need(state: State) -> str:
    return "retrieve" if state["need_retrieval"] else "direct_answer"


def route_grounded(state: State) -> str:
    if state["grounded"] or state["tries"] >= MAX_TRIES:
        return END
    return "retrieve"


def build_graph():
    g = StateGraph(State)
    for name, fn in [("router", router), ("direct_answer", direct_answer),
                     ("retrieve", retrieve), ("answer", answer),
                     ("check_grounded", check_grounded)]:
        g.add_node(name, fn)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", route_need,
                            {"retrieve": "retrieve", "direct_answer": "direct_answer"})
    g.add_edge("direct_answer", END)
    g.add_edge("retrieve", "answer")
    g.add_edge("answer", "check_grounded")
    g.add_conditional_edges("check_grounded", route_grounded,
                            {"retrieve": "retrieve", END: END})
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Self-RAG. Simple Qs skip retrieval; fact Qs retrieve + verify grounding.")
    print("Simple: 'What is 2+2?'   Fact: 'What is the SLO of auth-service?'\n")
    while True:
        try:
            q = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if q.lower() in {"quit", "exit", "q"}:
            return
        if not q:
            continue
        out = graph.invoke({"question": q})
        print(f"\nclaude > {out['answer']}\n")


if __name__ == "__main__":
    main()
