"""
Project 25 — Knowledge-graph / GraphRAG retrieval.

Extract (entity, relation, entity) triples from text into a graph, then answer
MULTI-HOP questions by traversing it — retrieval that captures relationships
plain vector search misses.

Uses networkx for the in-memory graph (no external DB needed).

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys

import anthropic
import networkx as nx
from dotenv import load_dotenv
from pydantic import BaseModel

import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_documents

MODEL = "claude-opus-5-5"

# Real service-dependency relationships from the Helios service catalog:
# each service -> depends-on -> its dependencies, and -> owned-by -> its team.
TEXT = load_documents()["docs/service_catalog.md"]


class Triple(BaseModel):
    source: str
    relation: str
    target: str


class Triples(BaseModel):
    triples: list[Triple]


def extract_triples(client, text: str) -> list[Triple]:
    resp = client.messages.create(
        model=MODEL, max_tokens=800,
        system=("Extract (source, relation, target) triples from the text. "
                "Normalize entity names (consistent casing). JSON: triples[]."),
        messages=[{"role": "user", "content": text}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Triples.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Triples.model_validate_json(raw).triples


def build_graph(triples: list[Triple]) -> nx.DiGraph:
    g = nx.DiGraph()
    for t in triples:
        g.add_edge(t.source.strip(), t.target.strip(), relation=t.relation.strip())
    return g


def find_seeds(g: nx.Graph, question: str) -> list[str]:
    """Naive entity matching: any node name appearing in the question."""
    ql = question.lower()
    return [n for n in g.nodes if n.lower() in ql]


def subgraph_facts(g: nx.DiGraph, seeds: list[str], hops: int = 2) -> list[str]:
    """Collect edges within `hops` of any seed node (bounded traversal)."""
    nodes = set(seeds)
    frontier = set(seeds)
    for _ in range(hops):
        nxt = set()
        for n in frontier:
            nxt |= set(g.successors(n)) | set(g.predecessors(n))
        nodes |= nxt
        frontier = nxt
    facts = []
    for u, v, data in g.edges(data=True):
        if u in nodes and v in nodes:
            facts.append(f"{u} --{data['relation']}--> {v}")
    return facts


def answer(client, question: str, facts: list[str]) -> str:
    ctx = "\n".join(facts) or "(no connected facts found)"
    resp = client.messages.create(
        model=MODEL, max_tokens=400,
        system="Answer using ONLY these graph facts. Explain the chain of hops.",
        messages=[{"role": "user", "content": f"GRAPH FACTS:\n{ctx}\n\nQ: {question}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()

    print("Extracting knowledge graph from the text...")
    triples = extract_triples(client, TEXT)
    g = build_graph(triples)
    print(f"   graph: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges")
    for u, v, d in g.edges(data=True):
        print(f"     {u} --{d['relation']}--> {v}")
    print("\nAsk a multi-hop question, or 'quit'.")
    print("Try: 'How is orders-service connected to redis-cache?'\n")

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
        seeds = find_seeds(g, q)
        print(f"   [seeds] {seeds}")
        facts = subgraph_facts(g, seeds, hops=3)
        print(f"\nclaude > {answer(client, q, facts)}\n")


if __name__ == "__main__":
    main()
