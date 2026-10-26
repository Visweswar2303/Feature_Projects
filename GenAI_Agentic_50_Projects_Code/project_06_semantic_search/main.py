"""
Project 6 — Embeddings + semantic search over your notes.

Turn text into vectors and find the chunks most similar to a query. This is the
RETRIEVAL half of RAG — no generation yet. You learn what embeddings measure and
why normalized inner product equals cosine similarity.

Everything runs locally and free (sentence-transformers + FAISS). No API key
needed for this one.

Run:
    pip install -r requirements.txt
    python main.py
"""

import sys
import pathlib

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks

# A small, fast, high-quality embedding model (384-dim).
EMBED_MODEL = "all-MiniLM-L6-v2"
CHUNK_SIZE = 240      # characters
CHUNK_OVERLAP = 40    # characters repeated between adjacent chunks


def main() -> None:
    print(f"Loading embedding model '{EMBED_MODEL}' (first run downloads it)...")
    model = SentenceTransformer(EMBED_MODEL)

    # Chunks come from the shared DevOps docs/runbooks (service catalog,
    # engineering policies, FAQ, runbooks) instead of hardcoded notes.
    chunks = [c["text"] for c in load_chunks(size=CHUNK_SIZE, overlap=CHUNK_OVERLAP)]
    print(f"Split docs into {len(chunks)} chunks.\n")

    # normalize_embeddings=True -> unit vectors, so inner product == cosine sim.
    embeddings = model.encode(chunks, normalize_embeddings=True)
    dim = embeddings.shape[1]

    # IndexFlatIP = exact inner-product search. On unit vectors that's cosine.
    index = faiss.IndexFlatIP(dim)
    index.add(np.asarray(embeddings, dtype="float32"))

    print("Ask about the DevOps docs (or 'quit'). Returns the top-3 chunks.")
    print("Try: 'Who owns orders-service?' or 'Can I deploy on Friday?'\n")
    while True:
        try:
            query = input("query > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if query.lower() in {"quit", "exit", "q"}:
            return
        if not query:
            continue

        q_vec = model.encode([query], normalize_embeddings=True)
        scores, ids = index.search(np.asarray(q_vec, dtype="float32"), k=3)

        print()
        for rank, (score, idx) in enumerate(zip(scores[0], ids[0]), start=1):
            print(f"  #{rank}  score={score:.3f}")
            print(f"       {chunks[idx]}\n")


if __name__ == "__main__":
    main()
