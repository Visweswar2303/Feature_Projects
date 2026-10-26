"""Standalone ingest + demo runner.

Usage (from project root):
    python -m scripts.run_demo

Loads all seed data into ChromaDB, then runs a few sample searches and
agent questions so you can see the stack working end-to-end (offline by default).
"""
from __future__ import annotations

from services.agents.rag_agent import ask
from services.rag.vector_store import VectorStore
from db.seeds.pharma_seed import all_documents


def main() -> None:
    store = VectorStore()
    print("Ingesting seed data...")
    counts = store.ingest(all_documents())
    print(f"  ingested: {counts} (total {sum(counts.values())})\n")

    print("=== Semantic search: 'metformin kidney disease dosing' ===")
    for r in store.search("metformin kidney disease dosing", top_k=3):
        print(f"  [{r['id']} / {r['collection']}] dist={r['distance']:.3f}")
        print(f"    {r['text'][:120]}...")
    print()

    questions = [
        "What are the renal precautions for metformin?",
        "How should a manufacturing deviation be classified and handled?",
        "What does ICH Q9 cover?",
    ]
    for q in questions:
        print(f"=== Ask: {q} ===")
        res = ask(q)
        print(f"  grounded={res['grounded']}  sources={[s['id'] for s in res['sources']]}")
        print(f"  answer: {res['answer'][:200]}...\n")


if __name__ == "__main__":
    main()
