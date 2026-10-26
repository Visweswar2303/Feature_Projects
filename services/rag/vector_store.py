"""ChromaDB-backed vector store with ingest + retrieval (incl. MMR re-ranking)."""
from __future__ import annotations

import chromadb

from services.config import settings
from services.embeddings.embedder import get_embedder

COLLECTIONS = ["drug_formulations", "sops", "regulatory_docs", "enterprise_knowledge"]


class VectorStore:
    def __init__(self) -> None:
        self.client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self.embedder = get_embedder()
        self._collections = {
            name: self.client.get_or_create_collection(name) for name in COLLECTIONS
        }

    # ----- ingest -----
    def ingest(self, documents: list[dict]) -> dict[str, int]:
        """documents: items from pharma_seed.all_documents()."""
        by_collection: dict[str, list[dict]] = {name: [] for name in COLLECTIONS}
        for doc in documents:
            by_collection.setdefault(doc["collection"], []).append(doc)

        counts: dict[str, int] = {}
        for name, docs in by_collection.items():
            if not docs:
                continue
            col = self._collections[name]
            embeddings = self.embedder.embed([d["text"] for d in docs])
            col.upsert(
                ids=[d["id"] for d in docs],
                documents=[d["text"] for d in docs],
                embeddings=embeddings,
                metadatas=[d["metadata"] for d in docs],
            )
            counts[name] = len(docs)
        return counts

    # ----- retrieval -----
    def search(self, query: str, collection: str | None = None,
               top_k: int | None = None) -> list[dict]:
        """Return top_k results. If collection is None, search all and merge."""
        top_k = top_k or settings.rag_top_k
        fetch_k = max(settings.rag_fetch_k, top_k)
        query_vec = self.embedder.embed([query])[0]

        targets = [collection] if collection else COLLECTIONS
        pooled: list[dict] = []
        for name in targets:
            col = self._collections[name]
            n = min(fetch_k, max(col.count(), 1))
            if col.count() == 0:
                continue
            res = col.query(query_embeddings=[query_vec], n_results=n,
                            include=["documents", "metadatas", "distances", "embeddings"])
            for i in range(len(res["ids"][0])):
                pooled.append({
                    "id": res["ids"][0][i],
                    "collection": name,
                    "text": res["documents"][0][i],
                    "metadata": res["metadatas"][0][i],
                    "distance": res["distances"][0][i],
                    "embedding": res["embeddings"][0][i],
                })

        pooled.sort(key=lambda d: d["distance"])
        if settings.rag_use_mmr:
            selected = _mmr(query_vec, pooled, top_k, settings.rag_mmr_lambda)
        else:
            selected = pooled[:top_k]

        for d in selected:
            d.pop("embedding", None)
        return selected


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _mmr(query_vec: list[float], candidates: list[dict], k: int,
         lambda_mult: float) -> list[dict]:
    """Maximal Marginal Relevance: balance relevance to query vs diversity.

    Picks items that are close to the query but far from already-picked items,
    so results aren't near-duplicates. lambda_mult=1 is pure relevance, 0 is
    pure diversity.
    """
    if not candidates:
        return []
    selected: list[dict] = []
    remaining = candidates[:]
    while remaining and len(selected) < k:
        best, best_score = None, float("-inf")
        for cand in remaining:
            relevance = _dot(query_vec, cand["embedding"])
            diversity = max((_dot(cand["embedding"], s["embedding"]) for s in selected),
                            default=0.0)
            score = lambda_mult * relevance - (1 - lambda_mult) * diversity
            if score > best_score:
                best, best_score = cand, score
        selected.append(best)
        remaining.remove(best)
    return selected
