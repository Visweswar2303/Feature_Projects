"""
Project 24 — Multi-source agentic RAG (docs + SQL + web).

An agent that ROUTES each question to the right source — vector docs, a SQL
database (text-to-SQL), or live web — and fuses the results. Realistic enterprise
RAG spans structured + unstructured + live data.

Uses a local SQLite DB (read-only connection) for the SQL source.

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
from data.devops_data import load_chunks, db_connect, db_schema

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"

# Unstructured source: DevOps docs (service catalog / policies / runbooks).
DOCS = [c["text"] for c in load_chunks()]
WEB_TOOLS = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 3}]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(DOCS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))


# Structured source: the real DevOps SQLite DB, opened READ-ONLY so a
# model-written query can never mutate data.
DB = db_connect(read_only=True)


class Route(BaseModel):
    source: str  # 'docs' | 'sql' | 'web'


class SQL(BaseModel):
    query: str


class State(TypedDict):
    question: str
    source: str
    answer: str


def router(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=80,
        system=("Route the question to ONE source. 'sql' for numbers/metrics "
                "(services, incidents, metrics, tickets — error rates, latency, "
                "counts), 'docs' for policy/catalog/runbook/how-to questions, "
                "'web' for current external info. JSON: source."),
        messages=[{"role": "user", "content": state["question"]}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Route.model_json_schema()}},
    )
    src = Route.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).source
    print(f"   [route] {src}")
    return {"source": src}


def docs_node(state: State) -> dict:
    q = embedder.encode([state["question"]], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(q, dtype="float32"), 2)
    ctx = "\n".join(DOCS[i] for i in ids[0])
    resp = client.messages.create(
        model=MODEL, max_tokens=400, system="Answer from the context only.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {state['question']}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}


def sql_node(state: State) -> dict:
    schema = db_schema()
    resp = client.messages.create(
        model=MODEL, max_tokens=150,
        system=f"Write ONE read-only SQLite SELECT for the question. Schema:\n{schema}\n"
               "JSON: query.",
        messages=[{"role": "user", "content": state["question"]}],
        output_config={"format": {"type": "json_schema",
                                  "schema": SQL.model_json_schema()}},
    )
    sql = SQL.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).query
    print(f"   [sql] {sql}")
    # Safety: only allow SELECT. Never run model-written writes.
    if not sql.strip().lower().startswith("select"):
        return {"answer": "Refused: only read-only SELECT queries are allowed."}
    try:
        rows = DB.execute(sql).fetchall()
    except Exception as e:
        return {"answer": f"SQL error: {e}"}
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        system="Answer the question in words using the SQL result rows.",
        messages=[{"role": "user",
                   "content": f"Q: {state['question']}\nSQL: {sql}\nROWS: {rows}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}


def web_node(state: State) -> dict:
    messages = [{"role": "user", "content": state["question"]}]
    while True:
        resp = client.messages.create(
            model=MODEL, max_tokens=800,
            system="Use web_search, then answer with a Sources list.",
            tools=WEB_TOOLS, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "pause_turn":
            continue
        return {"answer": "".join(b.text for b in resp.content if b.type == "text")}


def pick(state: State) -> str:
    return {"docs": "docs_node", "sql": "sql_node", "web": "web_node"}.get(
        state["source"], "docs_node")


def build_graph():
    g = StateGraph(State)
    g.add_node("router", router)
    g.add_node("docs_node", docs_node)
    g.add_node("sql_node", sql_node)
    g.add_node("web_node", web_node)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", pick,
                            {"docs_node": "docs_node", "sql_node": "sql_node",
                             "web_node": "web_node"})
    for n in ("docs_node", "sql_node", "web_node"):
        g.add_edge(n, END)
    return g.compile()


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    graph = build_graph()
    print("Multi-source agentic RAG (docs / SQL / web). Ask, or 'quit'.")
    print("SQL:  'Which service had the highest error rate last week?'")
    print("Docs: 'What is the on-call escalation path?'")
    print("Web:  'What's today's date in UTC?'\n")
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
