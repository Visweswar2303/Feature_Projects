"""
Project 26 — RAG evaluation harness.

Measure RAG objectively instead of "it feels good." We score each pipeline on:
  - faithfulness: is the answer supported by the retrieved context? (no hallucination)
  - answer_relevance: does the answer actually address the question?
  - context_precision: were the retrieved chunks relevant?

We use an LLM-as-judge (a strong model grading on a 1-5 scale) — the same idea
RAGAS implements. This is self-contained so it always runs; swapping in the
`ragas` library is a noted exercise.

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

# A tiny gold eval set — facts answerable from the Helios docs/FAQ/policies.
EVAL = [
    {"q": "Who owns the orders-service?",
     "truth": "the Commerce Team"},
    {"q": "What is the SLO for the api-gateway?",
     "truth": "99.95% availability with p95 latency under 150 ms"},
    {"q": "Can I deploy to production on Friday?",
     "truth": "no, except declared emergencies approved by a team lead"},
]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(CORPUS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))


class Score(BaseModel):
    score: int        # 1-5
    reason: str


def retrieve(q: str, k: int) -> list[str]:
    v = embedder.encode([q], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(v, dtype="float32"), min(k, len(CORPUS)))
    return [CORPUS[i] for i in ids[0]]


def rag_answer(q: str, k: int) -> tuple[str, list[str]]:
    ctx_list = retrieve(q, k)
    ctx = "\n".join(ctx_list)
    resp = client.messages.create(
        model=MODEL, max_tokens=300, system="Answer using ONLY the context.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {q}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text"), ctx_list


def judge(dimension: str, prompt: str) -> int:
    resp = client.messages.create(
        model=MODEL, max_tokens=200,
        system=(f"You are an impartial grader for '{dimension}'. "
                "Score 1 (poor) to 5 (excellent). JSON: score, reason."),
        messages=[{"role": "user", "content": prompt}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Score.model_json_schema()}},
    )
    return Score.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).score


def evaluate_pipeline(name: str, k: int) -> dict:
    faith = rel = prec = 0
    for row in EVAL:
        ans, ctx_list = rag_answer(row["q"], k)
        ctx = "\n".join(ctx_list)
        faith += judge("faithfulness",
                       f"CONTEXT:\n{ctx}\n\nANSWER:\n{ans}\n\n"
                       "Is the answer fully supported by the context?")
        rel += judge("answer_relevance",
                     f"QUESTION: {row['q']}\nANSWER: {ans}\n\n"
                     "Does the answer directly address the question?")
        prec += judge("context_precision",
                      f"QUESTION: {row['q']}\nRETRIEVED:\n{ctx}\n\n"
                      "How relevant are the retrieved chunks to the question?")
    n = len(EVAL)
    return {"pipeline": name, "faithfulness": faith / n,
            "relevance": rel / n, "precision": prec / n}


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    print("Scoring two RAG variants (k=1 narrow vs k=3 broad)...\n")

    results = [evaluate_pipeline("k=1 (narrow)", 1),
               evaluate_pipeline("k=3 (broad)", 3)]

    print(f"{'pipeline':<16}{'faithful':<11}{'relevance':<12}{'precision':<11}")
    print("-" * 50)
    for r in results:
        print(f"{r['pipeline']:<16}{r['faithfulness']:<11.2f}"
              f"{r['relevance']:<12.2f}{r['precision']:<11.2f}")
    print("\nPick the winner by DATA, not vibes. Read faithfulness AND relevance "
          "together — high relevance with low faithfulness means confident hallucination.")


if __name__ == "__main__":
    main()
