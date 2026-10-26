"""
Project 19 — Query rewriting + HyDE.

Improve retrieval two ways:
  1. Multi-query: rewrite the user's messy question into several clean search
     queries, retrieve for each, merge + dedup.
  2. HyDE (Hypothetical Document Embeddings): draft a FAKE answer, embed THAT,
     and retrieve by it — often closer to the real documents than the question.

We compare recall vs plain retrieval on a tiny corpus.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
import pathlib

import anthropic
import faiss
import numpy as np
from dotenv import load_dotenv
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_chunks

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"

# Corpus = chunks of the shared DevOps docs/runbooks.
CORPUS = [c["text"] for c in load_chunks()]


class Queries(BaseModel):
    queries: list[str]


class Retriever:
    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        vecs = self.embedder.encode(CORPUS, normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(np.asarray(vecs, dtype="float32"))

    def search(self, text: str, k: int = 2) -> list[int]:
        q = self.embedder.encode([text], normalize_embeddings=True)
        _, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        return ids[0].tolist()


def rewrite_queries(client, question: str) -> list[str]:
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        system="Rewrite the question into 3 diverse search queries. Keep them on-topic.",
        messages=[{"role": "user", "content": f"QUESTION: {question}\nReturn JSON queries[]."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Queries.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Queries.model_validate_json(raw).queries


def hyde(client, question: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=150,
        system="Write a short, plausible 1-2 sentence ANSWER to the question "
               "(it's okay if you're unsure — we only use it for retrieval).",
        messages=[{"role": "user", "content": question}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    r = Retriever()
    print("Compare plain vs multi-query vs HyDE retrieval. Ask a question, or 'quit'.")
    print("Try: 'orders-service is throwing errors on Friday, can I ship a fix?'\n")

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

        plain = set(r.search(q))
        print(f"\n   plain:       {sorted(plain)} -> {[CORPUS[i] for i in sorted(plain)]}")

        multi = set()
        for rq in rewrite_queries(client, q):
            multi.update(r.search(rq))
        print(f"   multi-query: {sorted(multi)}")

        h = hyde(client, q)
        hyde_hits = set(r.search(h))
        print(f"   HyDE answer: {h!r}")
        print(f"   HyDE:        {sorted(hyde_hits)}")
        print(f"   union multi+hyde: {sorted(multi | hyde_hits)}\n")


if __name__ == "__main__":
    main()
