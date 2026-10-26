"""Hierarchical chunking + small-to-big (parent-document) retrieval with MMR
(README §8). Child chunks are indexed for precise matching; their parent chunks are
returned for rich context."""
from __future__ import annotations
import re
import uuid
import numpy as np

from .config import settings
from .embedding import embed, tokenize


def _split_tokens(text: str, size: int, overlap: int = 0) -> list[str]:
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks, cur, clen = [], [], 0
    for s in sents:
        n = len(tokenize(s))
        if cur and clen + n > size:
            chunks.append(" ".join(cur))
            carried = " ".join(cur).split()[-overlap:] if overlap else []
            cur = [" ".join(carried)] if carried else []
            clen = len(carried)
        cur.append(s); clen += n
    if cur:
        chunks.append(" ".join(cur).strip())
    return [c for c in chunks if c]


class Parent:
    def __init__(self, text, section, order):
        self.id = "p_" + uuid.uuid4().hex[:6]
        self.text = text
        self.section = section
        self.order = order


class Child:
    def __init__(self, text, parent: Parent, order):
        self.id = "ch_" + uuid.uuid4().hex[:6]
        self.text = text
        self.parent = parent
        self.order = order
        self.vector = embed(text)


class HierarchicalDoc:
    """Stores parents + children for one document; supports small-to-big retrieval."""

    def __init__(self):
        self.parents: list[Parent] = []
        self.children: list[Child] = []
        self._matrix: np.ndarray | None = None

    def build(self, text: str) -> None:
        self.parents, self.children = [], []
        # parents = large windows (≈ sections); children = small windows within each
        parent_texts = _split_tokens(text, settings.parent_tokens)
        for pi, pt in enumerate(parent_texts):
            p = Parent(pt, section=f"Section {pi + 1}", order=pi)
            self.parents.append(p)
            for ci, ct in enumerate(_split_tokens(pt, settings.child_tokens, overlap=8)):
                self.children.append(Child(ct, p, ci))
        self._matrix = np.vstack([c.vector for c in self.children]) if self.children else None

    def retrieve(self, query: str, k: int = 6):
        """Retrieve top child chunks, expand to unique parents (small-to-big), MMR-diversified."""
        if not self.children:
            return []
        qv = embed(query)
        sims = self._matrix @ qv
        order = list(np.argsort(sims)[::-1])

        # MMR over children
        lam = settings.mmr_lambda
        selected: list[int] = []
        cand = order[: max(k * 4, 12)]
        while cand and len(selected) < k:
            best, best_score = None, -1e9
            for i in cand:
                div = 0.0
                if selected:
                    div = max(float(self._matrix[i] @ self._matrix[j]) for j in selected)
                score = lam * float(sims[i]) - (1 - lam) * div
                if score > best_score:
                    best, best_score = i, score
            selected.append(best)
            cand.remove(best)

        # expand to parents (dedup, preserve document order)
        seen, parents = set(), []
        for i in selected:
            p = self.children[i].parent
            if p.id not in seen:
                seen.add(p.id)
                parents.append({
                    "parent_id": p.id, "section": p.section, "order": p.order,
                    "content": p.text,
                    "matched_child": self.children[i].text,
                    "score": round(float(sims[i]), 4),
                })
        parents.sort(key=lambda x: x["order"])
        return parents

    def all_sections(self):
        return [{"parent_id": p.id, "section": p.section, "content": p.text} for p in self.parents]
