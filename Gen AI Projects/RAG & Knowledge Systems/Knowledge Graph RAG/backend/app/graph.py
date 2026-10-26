"""In-memory knowledge graph + entity linking + k-hop subgraph retrieval (README §8).

Triple extraction: uses Claude if LLM_API_KEY is set; otherwise a dependency-free
pattern extractor (Subject VERB Object on simple sentences) so the graph builds offline.
Every relation keeps its source sentence as evidence (for the faithfulness guardrail).
"""
from __future__ import annotations
import re
import httpx
import numpy as np

from .config import settings
from .embedding import embed, tokenize


# ---------- triple extraction ----------
_REL_VERBS = {
    "acquired": "acquired", "bought": "acquired", "founded": "founded",
    "owns": "owns", "leads": "leads", "manages": "manages", "reports": "reports_to",
    "created": "created", "approved": "approved", "uses": "uses", "is": "is_a",
}


def _clean_entity(name: str) -> str:
    """Normalize an entity surface form: strip trailing punctuation/whitespace so
    'Beta Industries' and 'Beta Industries.' collapse to one node."""
    return name.strip().rstrip(".,;:!?").strip()


def _rule_extract(sentence: str) -> list[tuple[str, str, str]]:
    """Very small SVO extractor: '<Cap Phrase> <verb> <Cap Phrase>'."""
    triples = []
    # entities = capitalized multiword spans
    pattern = re.compile(r"([A-Z][\w&.-]*(?:\s+[A-Z][\w&.-]*)*)\s+(\w+)\s+([A-Z][\w&.-]*(?:\s+[A-Z][\w&.-]*)*)")
    for m in pattern.finditer(sentence):
        subj, verb, obj = m.group(1).strip(), m.group(2).lower(), m.group(3).strip()
        subj, obj = _clean_entity(subj), _clean_entity(obj)
        rel = _REL_VERBS.get(verb)
        if rel and subj and obj:
            triples.append((subj, rel, obj))
    return triples


def _llm_extract(text: str) -> list[tuple[str, str, str]] | None:
    if not settings.llm_api_key:
        return None
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.llm_model, "max_tokens": 600,
                  "system": "Extract (subject, relation, object) triples. One per line as "
                            "subject | relation | object. Only facts stated in the text.",
                  "messages": [{"role": "user", "content": text}]},
            timeout=40,
        )
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", []))
        triples = []
        for line in out.splitlines():
            parts = [p.strip() for p in line.split("|")]
            if len(parts) == 3 and all(parts):
                triples.append(tuple(parts))
        return triples or None
    except Exception:
        return None


class Graph:
    def __init__(self):
        self.nodes: dict[str, dict] = {}        # name -> {name, access_level, vector}
        self.edges: list[dict] = []             # {subject, relation, object, evidence}

    def reset(self):
        self.nodes, self.edges = {}, []

    def _ensure_node(self, name: str, access_level: int):
        if name not in self.nodes:
            self.nodes[name] = {"name": name, "access_level": access_level, "vector": embed(name)}

    def build(self, text: str, access_level: int = 1):
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())
        llm_triples = _llm_extract(text)
        if llm_triples is not None:
            for s, r, o in llm_triples:
                s, o = _clean_entity(s), _clean_entity(o)
                if not (s and o):
                    continue
                self._ensure_node(s, access_level); self._ensure_node(o, access_level)
                self.edges.append({"subject": s, "relation": r, "object": o, "evidence": text[:200]})
        else:
            for sent in sentences:
                for s, r, o in _rule_extract(sent):
                    self._ensure_node(s, access_level); self._ensure_node(o, access_level)
                    self.edges.append({"subject": s, "relation": r, "object": o, "evidence": sent})
        return {"nodes": len(self.nodes), "edges": len(self.edges)}

    def link_entities(self, query: str, access_level_max: int, top: int = 3):
        """Semantic entity linking: nearest nodes to query terms, ACL-filtered."""
        qv = embed(query)
        scored = []
        for name, node in self.nodes.items():
            if node["access_level"] > access_level_max:
                continue
            scored.append((name, float(node["vector"] @ qv)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return [n for n, s in scored[:top] if s > 0.2]

    def khop(self, entities: list[str], access_level_max: int, depth: int | None = None):
        """Collect edges within k hops of the linked entities (ACL-filtered)."""
        depth = depth or settings.khop_depth
        frontier = set(entities)
        visited = set(entities)
        collected = []
        for _ in range(depth):
            nxt = set()
            for e in self.edges:
                if e["subject"] in frontier or e["object"] in frontier:
                    # ACL: both endpoints must be visible
                    if (self.nodes.get(e["subject"], {}).get("access_level", 99) <= access_level_max and
                            self.nodes.get(e["object"], {}).get("access_level", 99) <= access_level_max):
                        collected.append(e)
                        for end in (e["subject"], e["object"]):
                            if end not in visited:
                                nxt.add(end); visited.add(end)
            frontier = nxt
            if not frontier:
                break
        # dedup
        seen, uniq = set(), []
        for e in collected:
            key = (e["subject"], e["relation"], e["object"])
            if key not in seen:
                seen.add(key); uniq.append(e)
        return uniq

    def has_relation(self, subject: str, relation: str, obj: str) -> bool:
        return any(e["subject"] == subject and e["relation"] == relation and e["object"] == obj
                   for e in self.edges)


graph = Graph()
