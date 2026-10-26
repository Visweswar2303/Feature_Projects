"""
Project 21 — Self-querying / metadata-filtered retrieval.

The model translates a natural question into a STRUCTURED filter (year, author,
category) PLUS a semantic query. We then retrieve with the filter applied, so
retrieval respects metadata — not just vector similarity.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
from typing import Optional

import anthropic
import faiss
import numpy as np
from dotenv import load_dotenv
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"

# Documents WITH metadata. Themed to the Helios DevOps scenario: each doc is a
# fact about a service, tagged with the owning team and a topic. The shared docs
# don't carry structured metadata, so this stays inline (the self-query mechanism
# needs structured fields to filter on).
DOCS = [
    {"text": "orders-service is owned by the Commerce Team; SLO 99.9% availability.", "service": "orders-service", "team": "Commerce", "topic": "ownership"},
    {"text": "api-gateway SLO is 99.95% availability with p95 latency under 150 ms.", "service": "api-gateway", "team": "Platform", "topic": "slo"},
    {"text": "If orders-service error rate spikes, check recent deploys and rollback.", "service": "orders-service", "team": "Commerce", "topic": "runbook"},
    {"text": "auth-service runs on Java 21 with 4 replicas and issues JWT tokens.", "service": "auth-service", "team": "Identity", "topic": "ownership"},
    {"text": "Rolling back a bad api-gateway deploy re-points to the previous image.", "service": "api-gateway", "team": "Platform", "topic": "runbook"},
]


# The filter schema we constrain the model to. Optional fields = "no constraint".
class SearchQuery(BaseModel):
    semantic_query: str
    service: Optional[str] = None
    team: Optional[str] = None
    topic: Optional[str] = None


class SelfQueryRetriever:
    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        vecs = self.embedder.encode([d["text"] for d in DOCS], normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(np.asarray(vecs, dtype="float32"))
        self.client = anthropic.Anthropic()

    def parse(self, question: str) -> SearchQuery:
        schema_hint = (
            "Fields: semantic_query (str), service "
            "('orders-service'|'api-gateway'|'auth-service'|null), team "
            "('Commerce'|'Platform'|'Identity'|null), topic "
            "('ownership'|'slo'|'runbook'|null). "
            "Only set a filter the user clearly asked for; else leave it null."
        )
        resp = self.client.messages.create(
            model=MODEL, max_tokens=200,
            system=f"Translate the question into a structured search query. {schema_hint}",
            messages=[{"role": "user", "content": question}],
            output_config={"format": {"type": "json_schema",
                                      "schema": SearchQuery.model_json_schema()}},
        )
        raw = "".join(b.text for b in resp.content if b.type == "text")
        return SearchQuery.model_validate_json(raw)

    def retrieve(self, sq: SearchQuery, k: int = 3) -> list[dict]:
        # Apply metadata filter first.
        candidates = [
            (i, d) for i, d in enumerate(DOCS)
            if (sq.service is None or d["service"] == sq.service)
            and (sq.team is None or d["team"] == sq.team)
            and (sq.topic is None or d["topic"] == sq.topic)
        ]
        if not candidates:
            # Graceful fallback: drop the filter rather than return nothing.
            print("   [no docs matched the filter — falling back to unfiltered]")
            candidates = list(enumerate(DOCS))

        qv = self.embedder.encode([sq.semantic_query], normalize_embeddings=True)[0]
        scored = sorted(
            candidates,
            key=lambda pair: -float(
                self.embedder.encode([pair[1]["text"]], normalize_embeddings=True)[0] @ qv
            ),
        )
        return [d for _, d in scored[:k]]


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    r = SelfQueryRetriever()
    print("Self-query retrieval. Ask with implicit filters, or 'quit'.")
    print("Try: 'What does the Commerce Team runbook say about orders-service?'\n")
    while True:
        try:
            q = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if q.lower() in {"quit", "exit", "q"}:
            return
        if not q:
            continue
        sq = r.parse(q)
        print(f"\n   parsed filter: {sq.model_dump()}")
        for d in r.retrieve(sq):
            print(f"     - [{d['service']} / {d['team']} / {d['topic']}] {d['text']}")
        print()


if __name__ == "__main__":
    main()
