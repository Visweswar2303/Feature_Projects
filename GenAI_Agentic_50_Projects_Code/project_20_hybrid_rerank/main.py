"""
Project 20 — Hybrid search + re-ranking.

Combine keyword (BM25) and vector search, fuse the two rankings with Reciprocal
Rank Fusion, then re-rank the short candidate list with a cross-encoder so the
best chunks rise to the top. Precision on real corpora needs both lexical and
semantic signals.

No API key needed — this is all local retrieval machinery.

Run:
    pip install -r requirements.txt
    python main.py
"""

import sys
import pathlib

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks

EMBED_MODEL = "all-MiniLM-L6-v2"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# Corpus = chunks of the shared DevOps docs/runbooks.
CORPUS = [c["text"] for c in load_chunks()]


def rrf(rank_lists: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: merge ranked id-lists into one ordering."""
    scores: dict[int, float] = {}
    for lst in rank_lists:
        for rank, doc_id in enumerate(lst):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    return [doc_id for doc_id, _ in sorted(scores.items(), key=lambda x: -x[1])]


def main() -> None:
    print("Loading models (first run downloads them)...")
    embedder = SentenceTransformer(EMBED_MODEL)
    reranker = CrossEncoder(RERANK_MODEL)

    # Vector index
    doc_vecs = embedder.encode(CORPUS, normalize_embeddings=True)

    # BM25 index (simple whitespace tokenization)
    tokenized = [d.lower().split() for d in CORPUS]
    bm25 = BM25Okapi(tokenized)

    print("Hybrid search + rerank. Ask a question, or 'quit'.")
    print("Try: 'what is the on-call escalation path for a sev-1?'\n")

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

        # Vector ranking
        qv = embedder.encode([query], normalize_embeddings=True)
        vec_scores = (doc_vecs @ qv[0])
        vec_rank = list(np.argsort(-vec_scores))

        # BM25 ranking
        bm25_scores = bm25.get_scores(query.lower().split())
        bm25_rank = list(np.argsort(-bm25_scores))

        # Fuse, take top candidates, then cross-encoder rerank
        fused = rrf([list(map(int, vec_rank)), list(map(int, bm25_rank))])[:4]
        pairs = [(query, CORPUS[i]) for i in fused]
        rerank_scores = reranker.predict(pairs)
        reranked = [fused[i] for i in np.argsort(-rerank_scores)]

        print(f"\n   vector top: {list(map(int, vec_rank[:3]))}")
        print(f"   bm25 top:   {list(map(int, bm25_rank[:3]))}")
        print(f"   fused:      {fused}")
        print(f"   RERANKED:   {reranked}")
        print(f"   best -> {CORPUS[reranked[0]]}\n")


if __name__ == "__main__":
    main()
