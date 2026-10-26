"""LangGraph agent: retrieve -> validate -> answer, grounded in the vector store.

Runs offline (templated answer from retrieved context) when offline_mode is on
or no API key is set; otherwise calls GPT-4 for the final synthesis.
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, StateGraph

from services.config import settings
from services.rag.vector_store import VectorStore

_store: VectorStore | None = None


def _get_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store


class AgentState(TypedDict):
    question: str
    collection: str | None
    contexts: list[dict]
    grounded: bool
    answer: str


def retrieve_node(state: AgentState) -> AgentState:
    results = _get_store().search(state["question"], collection=state.get("collection"))
    state["contexts"] = results
    return state


def validate_node(state: AgentState) -> AgentState:
    """Grounding gate: require at least one sufficiently-close context."""
    contexts = state["contexts"]
    # distance is lower = closer; keep any context under a loose threshold.
    state["grounded"] = any(c["distance"] < 1.5 for c in contexts) if contexts else False
    return state


def answer_node(state: AgentState) -> AgentState:
    if not state["grounded"]:
        state["answer"] = (
            "I don't have grounded information in the knowledge base to answer that "
            "confidently. Please refine the question or ingest the relevant documents."
        )
        return state

    context_block = "\n\n".join(
        f"[{c['id']} / {c['collection']}] {c['text']}" for c in state["contexts"]
    )

    if settings.offline_mode or not settings.openai_api_key:
        top = state["contexts"][0]
        state["answer"] = (
            f"Based on the knowledge base (top source {top['id']} in {top['collection']}):\n\n"
            f"{top['text']}\n\n"
            f"[Offline mode: templated answer grounded in {len(state['contexts'])} retrieved "
            f"source(s). Enable OpenAI for synthesized responses.]"
        )
        return state

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    resp = client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=[
            {"role": "system", "content":
                "You are a pharmaceutical knowledge assistant. Answer ONLY from the provided "
                "context. Cite source IDs in brackets. If the context is insufficient, say so. "
                "Add a reminder that outputs must be reviewed by a qualified professional."},
            {"role": "user", "content": f"Question: {state['question']}\n\nContext:\n{context_block}"},
        ],
        temperature=0.1,
    )
    state["answer"] = resp.choices[0].message.content or ""
    return state


def _build_graph():
    g = StateGraph(AgentState)
    g.add_node("retrieve", retrieve_node)
    g.add_node("validate", validate_node)
    g.add_node("answer", answer_node)
    g.set_entry_point("retrieve")
    g.add_edge("retrieve", "validate")
    g.add_edge("validate", "answer")
    g.add_edge("answer", END)
    return g.compile()


_graph = None


def ask(question: str, collection: str | None = None) -> dict:
    global _graph
    if _graph is None:
        _graph = _build_graph()
    final: AgentState = _graph.invoke(
        {"question": question, "collection": collection, "contexts": [],
         "grounded": False, "answer": ""}
    )
    return {
        "question": question,
        "answer": final["answer"],
        "grounded": final["grounded"],
        "sources": [{"id": c["id"], "collection": c["collection"],
                     "distance": round(c["distance"], 4)} for c in final["contexts"]],
    }
