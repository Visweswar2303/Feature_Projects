"""Two-stage hybrid retrieval (README §8): BM25 + dense → RRF fusion → cross-encoder rerank.

The index is in-process (NumPy + rank_bm25) so the app runs with no external services.
The cross-encoder is approximated by a lexical-overlap + dense-similarity scorer; swap
`rerank()` for a real cross-encoder (bge-reranker) in production.
"""
from __future__ import annotations
import uuid
import numpy as np
from rank_bm25 import BM25Okapi

from .config import settings
from .embedding import embed, chunk_text, tokenize


class Chunk:
    def __init__(self, document_id, title, content, page, section, department, access_level):
        self.chunk_id = "c_" + uuid.uuid4().hex[:8]
        self.document_id = document_id
        self.title = title
        self.content = content
        self.page = page
        self.section = section
        self.department = department
        self.access_level = access_level
        self.vector = embed(content)


class HybridIndex:
    """In-memory store + BM25 + dense cosine. Mandatory metadata/ACL filtering applied
    *inside* retrieval (README §9.2 guardrail #5) — never bypassable from the request body."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._bm25: BM25Okapi | None = None
        self._matrix: np.ndarray | None = None

    def add_document(self, document_id, title, content, department, access_level) -> int:
        pieces = chunk_text(content)
        for i, piece in enumerate(pieces):
            self._chunks.append(
                Chunk(document_id, title, piece, page=i + 1,
                      section=title, department=department, access_level=access_level)
            )
        self._rebuild()
        return len(pieces)

    def delete_document(self, document_id: str) -> int:
        before = len(self._chunks)
        self._chunks = [c for c in self._chunks if c.document_id != document_id]
        self._rebuild()
        return before - len(self._chunks)

    def _rebuild(self) -> None:
        if not self._chunks:
            self._bm25, self._matrix = None, None
            return
        self._bm25 = BM25Okapi([tokenize(c.content) for c in self._chunks])
        self._matrix = np.vstack([c.vector for c in self._chunks])

    def _passes_filter(self, c: Chunk, department, access_level_max) -> bool:
        if department and c.department != department:
            return False
        return c.access_level <= access_level_max

    def search(self, query: str, department, access_level_max):
        """Return fused + reranked candidates with all component scores."""
        if not self._chunks:
            return []

        idxs = [i for i, c in enumerate(self._chunks)
                if self._passes_filter(self._chunks[i], department, access_level_max)]
        if not idxs:
            return []

        # --- lexical (BM25) ---
        bm25_scores = self._bm25.get_scores(tokenize(query))
        # --- dense (cosine) ---
        qv = embed(query)
        dense_scores = self._matrix @ qv

        lex_rank = sorted(idxs, key=lambda i: bm25_scores[i], reverse=True)
        den_rank = sorted(idxs, key=lambda i: dense_scores[i], reverse=True)

        k = settings.rrf_k
        fused: dict[int, float] = {}
        for rank, i in enumerate(lex_rank):
            fused[i] = fused.get(i, 0.0) + 1.0 / (k + rank)
        for rank, i in enumerate(den_rank):
            fused[i] = fused.get(i, 0.0) + 1.0 / (k + rank)

        top = sorted(fused, key=lambda i: fused[i], reverse=True)[: settings.first_stage_k]

        # --- rerank (approx cross-encoder): blend dense sim + lexical overlap ---
        q_toks = set(tokenize(query))
        reranked = []
        for i in top:
            c = self._chunks[i]
            overlap = len(q_toks & set(tokenize(c.content))) / (len(q_toks) or 1)
            rr = 0.6 * float(dense_scores[i]) + 0.4 * overlap
            reranked.append((i, rr, float(bm25_scores[i]), float(dense_scores[i]), fused[i]))
        reranked.sort(key=lambda t: t[1], reverse=True)

        out = []
        for i, rr, lex, den, fu in reranked[: settings.rerank_top_n]:
            c = self._chunks[i]
            out.append({
                "chunk_id": c.chunk_id, "document_id": c.document_id, "title": c.title,
                "content": c.content, "page": c.page, "section": c.section,
                "department": c.department, "access_level": c.access_level,
                "score_lexical": round(lex, 4), "score_dense": round(den, 4),
                "score_fused": round(fu, 4), "score_rerank": round(rr, 4),
            })
        return out


index = HybridIndex()
