"""Hybrid retrieval core: BM25 + dense, RRF or weighted fusion, approx cross-encoder
rerank. Exposes per-component scores for research/ablation (README §8)."""
from __future__ import annotations
import uuid
import numpy as np
from rank_bm25 import BM25Okapi

from .config import settings
from .embedding import embed, tokenize


class Doc:
    def __init__(self, content: str, metadata: dict):
        self.id = metadata.get("id") or ("c_" + uuid.uuid4().hex[:8])
        self.content = content
        self.metadata = metadata
        self.vector = embed(content)


class HybridIndex:
    def __init__(self) -> None:
        self._docs: list[Doc] = []
        self._bm25: BM25Okapi | None = None
        self._matrix: np.ndarray | None = None

    def index(self, documents: list[dict]) -> int:
        for d in documents:
            self._docs.append(Doc(d["content"], d.get("metadata", {}) | {"id": d.get("id")}))
        self._rebuild()
        return len(documents)

    def _rebuild(self):
        if not self._docs:
            self._bm25, self._matrix = None, None
            return
        self._bm25 = BM25Okapi([tokenize(d.content) for d in self._docs])
        self._matrix = np.vstack([d.vector for d in self._docs])

    def _filter_idx(self, filters: dict | None):
        if not filters:
            return list(range(len(self._docs)))
        out = []
        for i, d in enumerate(self._docs):
            if all(d.metadata.get(k) == v for k, v in filters.items()):
                out.append(i)
        return out

    @staticmethod
    def _minmax(scores: dict[int, float]) -> dict[int, float]:
        if not scores:
            return {}
        vals = list(scores.values())
        lo, hi = min(vals), max(vals)
        if hi - lo < 1e-9:
            return {k: 0.0 for k in scores}
        return {k: (v - lo) / (hi - lo) for k, v in scores.items()}

    def search(self, query: str, k: int, mode: str, fusion: str, rerank: bool, filters: dict | None):
        if not self._docs:
            return []
        idxs = self._filter_idx(filters)
        if not idxs:
            return []

        bm25 = self._bm25.get_scores(tokenize(query))
        qv = embed(query)
        dense = self._matrix @ qv

        lex_scores = {i: float(bm25[i]) for i in idxs}
        den_scores = {i: float(dense[i]) for i in idxs}

        if mode == "lexical":
            ranked = sorted(idxs, key=lambda i: lex_scores[i], reverse=True)
            fused = lex_scores
        elif mode == "dense":
            ranked = sorted(idxs, key=lambda i: den_scores[i], reverse=True)
            fused = den_scores
        else:  # hybrid
            if fusion == "weighted":
                a = settings.hybrid_alpha
                nl, nd = self._minmax(lex_scores), self._minmax(den_scores)
                fused = {i: a * nd[i] + (1 - a) * nl[i] for i in idxs}
            else:  # rrf
                lex_rank = sorted(idxs, key=lambda i: lex_scores[i], reverse=True)
                den_rank = sorted(idxs, key=lambda i: den_scores[i], reverse=True)
                kk = settings.rrf_k
                fused = {i: 0.0 for i in idxs}
                for r, i in enumerate(lex_rank):
                    fused[i] += 1.0 / (kk + r)
                for r, i in enumerate(den_rank):
                    fused[i] += 1.0 / (kk + r)
            ranked = sorted(idxs, key=lambda i: fused[i], reverse=True)

        ranked = ranked[: settings.first_stage_k]

        if rerank:
            q_toks = set(tokenize(query))
            def rr(i):
                overlap = len(q_toks & set(tokenize(self._docs[i].content))) / (len(q_toks) or 1)
                return 0.6 * den_scores[i] + 0.4 * overlap
            ranked = sorted(ranked, key=rr, reverse=True)
            rerank_scores = {i: rr(i) for i in ranked}
        else:
            rerank_scores = {i: None for i in ranked}

        out = []
        for i in ranked[:k]:
            d = self._docs[i]
            out.append({
                "id": d.id, "content": d.content, "metadata": d.metadata,
                "score_lexical": round(lex_scores[i], 4),
                "score_dense": round(den_scores[i], 4),
                "score_fused": round(fused[i], 4),
                "score_rerank": (round(rerank_scores[i], 4) if rerank_scores[i] is not None else None),
            })
        return out


index = HybridIndex()
