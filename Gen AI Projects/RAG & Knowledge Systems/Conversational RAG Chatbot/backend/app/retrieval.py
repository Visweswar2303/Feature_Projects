"""Hybrid retrieval (BM25 + dense + RRF + approx rerank) over a shared KB. Self-contained."""
from __future__ import annotations
import uuid
import numpy as np
from rank_bm25 import BM25Okapi

from .config import settings
from .embedding import embed, tokenize


class Chunk:
    def __init__(self, content, title):
        self.id = "c_" + uuid.uuid4().hex[:8]
        self.content = content
        self.title = title
        self.vector = embed(content)


class Index:
    def __init__(self):
        self._chunks: list[Chunk] = []
        self._bm25 = None
        self._matrix = None

    def add(self, content, title):
        self._chunks.append(Chunk(content, title))
        self._bm25 = BM25Okapi([tokenize(c.content) for c in self._chunks])
        self._matrix = np.vstack([c.vector for c in self._chunks])

    def search(self, query: str):
        if not self._chunks:
            return []
        bm25 = self._bm25.get_scores(tokenize(query))
        dense = self._matrix @ embed(query)
        idxs = list(range(len(self._chunks)))
        lex_rank = sorted(idxs, key=lambda i: bm25[i], reverse=True)
        den_rank = sorted(idxs, key=lambda i: dense[i], reverse=True)
        k = settings.rrf_k
        fused = {i: 0.0 for i in idxs}
        for r, i in enumerate(lex_rank):
            fused[i] += 1.0 / (k + r)
        for r, i in enumerate(den_rank):
            fused[i] += 1.0 / (k + r)
        top = sorted(idxs, key=lambda i: fused[i], reverse=True)[:20]
        q = set(tokenize(query))
        def rr(i):
            ov = len(q & set(tokenize(self._chunks[i].content))) / (len(q) or 1)
            return 0.6 * float(dense[i]) + 0.4 * ov
        top.sort(key=rr, reverse=True)
        # content-term overlap (len>3) for the refusal floor — ignore stopwords
        cq = {t for t in tokenize(query) if len(t) > 3}
        def content_overlap(i):
            return len(cq & {t for t in tokenize(self._chunks[i].content) if len(t) > 3}) / (len(cq) or 1)
        return [{
            "chunk_id": self._chunks[i].id, "title": self._chunks[i].title,
            "content": self._chunks[i].content, "score": round(rr(i), 4),
            "overlap": round(content_overlap(i), 4),
        } for i in top[: settings.rerank_top_n]]


index = Index()
