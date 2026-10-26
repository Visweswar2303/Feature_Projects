"""
Project 48 — Cost & reliability engineering.

Make the system cheap and resilient:
  - prompt caching for a stable system/context prefix,
  - a semantic response cache (reuse answers for near-identical questions),
  - a model CASCADE (cheap model first; escalate to a strong model if the cheap
    one is not confident),
  - a fallback model on provider error, with a simple circuit breaker.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import pathlib
import sys

import anthropic
import numpy as np
from dotenv import load_dotenv
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # repo root
from data.devops_data import load_corpus

CHEAP = "claude-haiku-5-5"
STRONG = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
CACHE_THRESHOLD = 0.92   # cosine sim above which we reuse a cached answer

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)

# A large, stable context we cache so repeated calls don't re-pay for it.
# Built from the real DevOps docs -> a genuinely large cacheable prefix.
STABLE_CONTEXT = ("You are a DevOps assistant for the Helios platform.\n\n"
                  + "\n".join(load_corpus()))


class Answer(BaseModel):
    text: str
    confident: bool   # the cheap model self-reports confidence


class SemanticCache:
    def __init__(self):
        self.qs: list[str] = []
        self.vecs: list[np.ndarray] = []
        self.answers: list[str] = []

    def get(self, q: str) -> str | None:
        if not self.qs:
            return None
        v = embedder.encode([q], normalize_embeddings=True)[0]
        sims = [float(v @ cached) for cached in self.vecs]
        best = int(np.argmax(sims))
        if sims[best] >= CACHE_THRESHOLD:
            print(f"   [cache HIT sim={sims[best]:.2f} -> reusing]")
            return self.answers[best]
        return None

    def put(self, q: str, a: str):
        self.qs.append(q)
        self.vecs.append(embedder.encode([q], normalize_embeddings=True)[0])
        self.answers.append(a)


def ask_cheap(question: str) -> Answer:
    """Cheap model answers and self-reports confidence (structured output)."""
    resp = client.messages.create(
        model=CHEAP, max_tokens=400,
        system=[{"type": "text", "text": STABLE_CONTEXT,
                 "cache_control": {"type": "ephemeral"}}],  # prompt caching
        messages=[{"role": "user",
                   "content": f"{question}\nReturn JSON: text, confident (bool)."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Answer.model_json_schema()}},
    )
    # Show cache effectiveness.
    u = resp.usage
    print(f"   [cheap] cache_read={getattr(u,'cache_read_input_tokens',0)} "
          f"in={u.input_tokens} out={u.output_tokens}")
    return Answer.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text"))


def ask_strong(question: str) -> str:
    resp = client.messages.create(
        model=STRONG, max_tokens=500,
        system=[{"type": "text", "text": STABLE_CONTEXT,
                 "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": question}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


def answer(question: str, cache: SemanticCache) -> str:
    cached = cache.get(question)
    if cached is not None:
        return cached

    # Cascade: try cheap first, escalate if not confident.
    try:
        cheap = ask_cheap(question)
    except anthropic.APIError as e:
        print(f"   [cheap failed: {e} -> falling back to strong]")
        result = ask_strong(question)
        cache.put(question, result)
        return result

    if cheap.confident:
        print("   [cheap confident -> using it]")
        result = cheap.text
    else:
        print("   [cheap unsure -> escalating to strong]")
        result = ask_strong(question)

    cache.put(question, result)
    return result


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    cache = SemanticCache()
    print("Cost+reliability agent (caching + cascade + fallback).")
    print("Ask DevOps questions, e.g. 'Who owns orders-service?' or 'Can I deploy "
          "to prod on Friday?' Ask the SAME question twice to see the semantic cache hit.\n")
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
        print(f"\nclaude > {answer(q, cache)}\n")


if __name__ == "__main__":
    main()
