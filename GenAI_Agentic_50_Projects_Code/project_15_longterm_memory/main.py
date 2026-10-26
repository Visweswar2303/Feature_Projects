"""
Project 15 — Persistent long-term memory (vector-backed).

An agent whose memory survives restarts. Salient facts are embedded and stored
on disk (FAISS index + a JSON sidecar). On each query we retrieve the most
relevant memories and inject them into the system prompt. Combines Tier 1
retrieval with agents.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import json
import os
import sys
from pathlib import Path

import anthropic
import faiss
import numpy as np
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
STORE_DIR = Path(__file__).parent / "memory_store"
STORE_DIR.mkdir(exist_ok=True)
INDEX_PATH = STORE_DIR / "memories.faiss"
META_PATH = STORE_DIR / "memories.json"
TOP_K = 3


class MemoryStore:
    """Vector memory persisted to disk so it survives restarts."""

    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        self.dim = self.embedder.get_sentence_embedding_dimension()
        if INDEX_PATH.exists() and META_PATH.exists():
            self.index = faiss.read_index(str(INDEX_PATH))
            self.facts = json.loads(META_PATH.read_text(encoding="utf-8"))
            print(f"   [loaded {len(self.facts)} memories from disk]")
        else:
            self.index = faiss.IndexFlatIP(self.dim)
            self.facts = []

    def _save(self):
        faiss.write_index(self.index, str(INDEX_PATH))
        META_PATH.write_text(json.dumps(self.facts), encoding="utf-8")

    def remember(self, fact: str):
        vec = self.embedder.encode([fact], normalize_embeddings=True)
        self.index.add(np.asarray(vec, dtype="float32"))
        self.facts.append(fact)
        self._save()
        print(f"   [remembered] {fact}")

    def recall(self, query: str, k: int = TOP_K) -> list[str]:
        if not self.facts:
            return []
        q = self.embedder.encode([query], normalize_embeddings=True)
        k = min(k, len(self.facts))
        scores, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        # Only return reasonably relevant memories (score threshold).
        return [self.facts[i] for i, s in zip(ids[0], scores[0]) if s > 0.25]


# One tool: let the model decide what's worth remembering.
REMEMBER_TOOL = [{
    "name": "remember",
    "description": "Store a durable fact about the user for future conversations. "
                   "Use ONLY for lasting info (preferences, names, goals), not chit-chat.",
    "input_schema": {"type": "object",
                     "properties": {"fact": {"type": "string"}},
                     "required": ["fact"]},
}]


def chat(client, store: MemoryStore, user_text: str) -> str:
    recalled = store.recall(user_text)
    mem_block = "\n".join(f"- {m}" for m in recalled) or "(none yet)"
    system = (
        "You are an assistant with long-term memory.\n"
        f"KNOWN FACTS ABOUT THE USER:\n{mem_block}\n"
        "Use them when relevant. Call `remember` when the user shares durable info."
    )
    messages = [{"role": "user", "content": user_text}]
    for _ in range(4):
        resp = client.messages.create(
            model=MODEL, max_tokens=800, system=system,
            tools=REMEMBER_TOOL, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                store.remember(b.input["fact"])
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": "stored"})
        messages.append({"role": "user", "content": results})
    return "[stopped]"


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    store = MemoryStore()
    print("Agent with persistent memory. Tell it facts, quit, re-run, and ask again.")
    print("Try: 'I'm allergic to peanuts and I love jazz.' then later 'suggest a snack'.\n")
    while True:
        try:
            text = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if text.lower() in {"quit", "exit", "q"}:
            return
        if not text:
            continue
        print(f"\nclaude > {chat(client, store, text)}\n")


if __name__ == "__main__":
    main()
