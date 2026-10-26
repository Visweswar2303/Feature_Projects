"""Shared dense+lexical retriever. Supports embedding a provided vector directly
(needed for HyDE, which retrieves using the hypothetical document's embedding)."""
from __future__ import annotations
import uuid
import numpy as np
from rank_bm25 import BM25Okapi

from .embedding import embed, tokenize


class Doc:
    def __init__(self, content, title):
        self.id = "c_" + uuid.uuid4().hex[:8]
        self.content = content
        self.title = title
        self.vector = embed(content)


class Index:
    def __init__(self):
        self._docs: list[Doc] = []
        self._bm25 = None
        self._matrix = None

    def add(self, content, title):
        self._docs.append(Doc(content, title))
        self._bm25 = BM25Okapi([tokenize(d.content) for d in self._docs])
        self._matrix = np.vstack([d.vector for d in self._docs])

    def search_with_text(self, query_text: str, k: int = 5):
        return self._search(embed(query_text), query_text, k)

    def search_with_vector(self, vector: np.ndarray, lexical_text: str, k: int = 5):
        """Dense search by an arbitrary vector (e.g. a HyDE hypothetical doc)."""
        return self._search(vector, lexical_text, k)

    def _search(self, qv, lexical_text, k):
        if not self._docs:
            return []
        dense = self._matrix @ qv
        bm25 = self._bm25.get_scores(tokenize(lexical_text))
        idxs = list(range(len(self._docs)))
        lr = sorted(idxs, key=lambda i: bm25[i], reverse=True)
        dr = sorted(idxs, key=lambda i: dense[i], reverse=True)
        fused = {i: 0.0 for i in idxs}
        for r, i in enumerate(lr):
            fused[i] += 1.0 / (60 + r)
        for r, i in enumerate(dr):
            fused[i] += 1.0 / (60 + r)
        top = sorted(idxs, key=lambda i: fused[i], reverse=True)[:k]
        return [{"id": self._docs[i].id, "title": self._docs[i].title,
                 "content": self._docs[i].content, "score": round(fused[i], 4),
                 "score_dense": round(float(dense[i]), 4)} for i in top]


index = Index()
