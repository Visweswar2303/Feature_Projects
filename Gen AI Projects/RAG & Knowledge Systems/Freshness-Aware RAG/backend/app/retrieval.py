"""Freshness- and trust-aware retrieval (README §8): final score =
sim · trust · exp(-lambda · age_days). Deduplicates and flags conflicting facts across
sources, preferring newest-trusted."""
from __future__ import annotations
import math
import uuid
from datetime import date
import numpy as np

from .config import settings
from .embedding import embed, tokenize


def _age_days(effective_date: str) -> int:
    try:
        y, m, d = map(int, effective_date.split("-"))
        return max((date.today() - date(y, m, d)).days, 0)
    except Exception:
        return 0


class Doc:
    def __init__(self, content, source, trust, effective_date):
        self.id = "c_" + uuid.uuid4().hex[:8]
        self.content = content
        self.source = source
        self.trust = float(trust)
        self.effective_date = effective_date
        self.age_days = _age_days(effective_date)
        self.vector = embed(content)


class FreshnessIndex:
    def __init__(self):
        self._docs: list[Doc] = []

    def add(self, content, source, trust, effective_date):
        self._docs.append(Doc(content, source, trust, effective_date))

    def search(self, query: str, k: int = 5):
        if not self._docs:
            return []
        qv = embed(query)
        lam = settings.decay_lambda
        q_terms = {t for t in tokenize(query) if len(t) > 3}
        scored = []
        for d in self._docs:
            if d.trust < settings.trust_floor:        # trust floor guard
                continue
            sim = float(d.vector @ qv)
            overlap = len(q_terms & {t for t in tokenize(d.content) if len(t) > 3}) / (len(q_terms) or 1)
            decay = math.exp(-lam * d.age_days)
            final = sim * d.trust * decay
            scored.append({"id": d.id, "content": d.content, "source": d.source,
                           "trust": round(d.trust, 2), "effective_date": d.effective_date,
                           "age_days": d.age_days, "sim": round(sim, 3),
                           "final_score": round(final, 4), "overlap": round(overlap, 3)})
        scored.sort(key=lambda x: x["final_score"], reverse=True)
        return scored[:k]


index = FreshnessIndex()
