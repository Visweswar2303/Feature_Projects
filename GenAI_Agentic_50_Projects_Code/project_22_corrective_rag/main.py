r"""
Project 22 — Corrective RAG (CRAG) with a retrieval grader. First LangGraph build.

A graph that GRADES whether retrieved chunks are actually relevant. If they are,
it answers. If not, it rewrites the query and falls back to web search before
answering. Your first real agentic retrieval loop, and your first LangGraph.

Graph:
    retrieve -> grade -> (relevant?) --yes--> generate -> END
                              \--no--> rewrite -> web_search -> generate -> END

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

# Local DevOps corpus (service catalog / policies / runbooks), so off-topic
# questions fall outside it and trigger the corrective web fallback.
CORPUS = [c["text"] for c in load_chunks()]

WEB_TOOLS = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 3}]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(CORPUS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))


class Grade(BaseModel):
    relevant: bool


# ── Graph state: a typed dict passed between nodes ────────────────────
class State(TypedDict):
    question: str
    docs: list[str]
    relevant: bool
    answer: str


def retrieve(state: State) -> dict:
    q = embedder.encode([state["question"]], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(q, dtype="float32"), 2)
    docs = [CORPUS[i] for i in ids[0]]
    print(f"   [retrieve] {docs}")
    return {"docs": docs}


def grade(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    resp = client.messages.create(
        model=MODEL, max_tokens=100,
        system="Judge if the context can answer the question. JSON: relevant (bool).",
        messages=[{"role": "user", "content": f"Q: {state['question']}\nCONTEXT:\n{ctx}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Grade.model_json_schema()}},
    )
    g = Grade.model_validate_json("".join(b.text for b in resp.content if b.type == "text"))
    print(f"   [grade] relevant={g.relevant}")
    return {"relevant": g.relevant}


def web_fallback(state: State) -> dict:
    """Rewrite + web search when local docs are irrelevant."""
    print("   [correct] local docs irrelevant -> web search")
    messages = [{"role": "user",
                 "content": f"Answer using web search, cite sources: {state['question']}"}]
    while True:
        resp = client.messages.create(
            model=MODEL, max_tokens=1000,
            system="Use web_search then answer with a Sources list.",
            tools=WEB_TOOLS, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "pause_turn":
            continue
        return {"answer": "".join(b.text for b in resp.content if b.type == "text")}


def generate(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    resp = client.messages.create(
        model=MODEL, max_tokens=600,
        system="Answer using ONLY the context.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {state['question']}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}


def route(state: State) -> str:
    return "generate" if state["relevant"] else "web_fallback"


def build_graph():
    g = StateGraph(State)
    g.add_node("retrieve", retrieve)
    g.add_node("grade", grade)
    g.add_node("web_fallback", web_fallback)
    g.add_node("generate", generate)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", route,
                            {"generate": "generate", "web_fallback": "web_fallback"})
    g.add_edge("generate", END)
    g.add_edge("web_fallback", END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Corrective RAG (LangGraph). In-corpus Qs answer locally; off-topic trigger web.")
    print("In-corpus: 'What is the SLO of api-gateway?'")
    print("Off-topic: 'Who won the last football world cup?'\n")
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
