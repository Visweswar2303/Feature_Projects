"""
Project 7 — Minimal RAG: retrieve -> augment -> answer with citations.

Join Project 6's retrieval to generation. We stuff the retrieved chunks into the
prompt, tell Claude to answer ONLY from them (and say "not in the documents"
otherwise), and show which sources it used. This is the canonical GenAI app.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
import pathlib

import anthropic
import faiss
import numpy as np
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
TOP_K = 3


class MiniRAG:
    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        # Corpus = chunks of the shared DevOps docs/runbooks.
        self.chunks = [c["text"] for c in load_chunks(size=200, overlap=40)]
        vecs = self.embedder.encode(self.chunks, normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(np.asarray(vecs, dtype="float32"))
        self.client = anthropic.Anthropic()

    def retrieve(self, query: str, k: int = TOP_K) -> list[tuple[int, float]]:
        q = self.embedder.encode([query], normalize_embeddings=True)
        scores, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        return list(zip(ids[0].tolist(), scores[0].tolist()))

    def answer(self, query: str) -> str:
        hits = self.retrieve(query)

        # Format the context with explicit source tags so the model can cite them.
        context = "\n\n".join(
            f"[Source {i+1} | chunk #{idx} | relevance {score:.2f}]\n{self.chunks[idx]}"
            for i, (idx, score) in enumerate(hits)
        )

        system = (
            "You answer using ONLY the provided context. If the answer is not in "
            "the context, reply exactly: 'That's not covered in the documents.' "
            "Cite the Source numbers you used in brackets, e.g. [Source 1]."
        )
        user = f"CONTEXT:\n{context}\n\nQUESTION: {query}\n\nANSWER (cite sources):"

        resp = self.client.messages.create(
            model=MODEL,
            max_tokens=512,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    print("Building the mini-RAG (first run downloads the embedder)...")
    rag = MiniRAG()
    print("Ask about the Helios DevOps docs (or 'quit').")
    print("Try: 'Who owns orders-service?' or 'Can I deploy on Friday?'\n")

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
        print(f"\nclaude > {rag.answer(q)}\n")


if __name__ == "__main__":
    main()
