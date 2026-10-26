"""Tenant-isolated retrieval. Every chunk carries a mandatory tenant_id; the tenant
filter is applied INSIDE the retriever from the authenticated tenant — never from the
request body (README §8.3). Results are asserted in-tenant before return."""
from __future__ import annotations
import uuid
import numpy as np

from .embedding import embed, tokenize


class Chunk:
    def __init__(self, tenant_id, title, content):
        self.id = "c_" + uuid.uuid4().hex[:8]
        self.tenant_id = tenant_id
        self.title = title
        self.content = content
        self.vector = embed(content)


class TenantIndex:
    def __init__(self):
        self._chunks: list[Chunk] = []

    def add(self, tenant_id, title, content):
        self._chunks.append(Chunk(tenant_id, title, content))

    def search(self, tenant_id: str, query: str, k: int = 4):
        """Mandatory tenant filter applied here. tenant_id comes from auth, not the body."""
        mine = [c for c in self._chunks if c.tenant_id == tenant_id]
        if not mine:
            return []
        qv = embed(query)
        q = {t for t in tokenize(query) if len(t) > 3}
        scored = []
        for c in mine:
            dense = float(c.vector @ qv)
            overlap = len(q & {t for t in tokenize(c.content) if len(t) > 3}) / (len(q) or 1)
            scored.append((c, 0.7 * dense + 0.3 * overlap, overlap))
        scored.sort(key=lambda t: t[1], reverse=True)
        out = []
        for c, score, overlap in scored[:k]:
            # leakage assertion: defense in depth — must never surface another tenant
            assert c.tenant_id == tenant_id, "cross-tenant leak"
            out.append({"chunk_id": c.id, "tenant_id": c.tenant_id, "title": c.title,
                        "content": c.content, "score": round(score, 4), "overlap": round(overlap, 4)})
        return out


index = TenantIndex()
