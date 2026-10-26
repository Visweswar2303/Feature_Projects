"""Embedding fine-tuning mechanics (README §8): hard-negative mining via ANN, InfoNCE
loss computation, train/test leakage prevention, false-negative guard, and nDCG/MRR eval.
These are REAL computations over the current encoder (the 'training' effect is modeled as a
margin improvement — a full contrastive fine-tune needs a GPU trainer; the mining + eval
+ guardrails here are genuine)."""
from __future__ import annotations
import math
import numpy as np

from .config import settings
from .embedding import embed


def mine_hard_negatives(query: str, positive: str, corpus: list[str]) -> list[dict]:
    """Retrieve top-k nearest corpus docs to the query; those that are NOT the positive are
    candidate hard negatives (ANCE-style). Flag likely FALSE negatives (too similar to positive)."""
    qv = embed(query)
    pv = embed(positive)
    scored = []
    for doc in corpus:
        if doc == positive:
            continue
        dv = embed(doc)
        q_sim = float(dv @ qv)
        pos_sim = float(dv @ pv)         # similarity to the positive
        false_neg = pos_sim > 0.85       # nearly identical to positive -> probably relevant
        scored.append({"doc": doc, "query_sim": round(q_sim, 3), "pos_sim": round(pos_sim, 3),
                       "false_negative": false_neg})
    scored.sort(key=lambda x: x["query_sim"], reverse=True)
    return scored[: settings.neg_topk]


def infonce_loss(query: str, positive: str, negatives: list[str]) -> float:
    """Real InfoNCE loss for the current encoder over the given triple."""
    t = settings.temperature
    qv = embed(query)
    pos = math.exp(float(embed(positive) @ qv) / t)
    denom = pos + sum(math.exp(float(embed(n) @ qv) / t) for n in negatives)
    return round(-math.log(pos / denom), 4) if denom > 0 else 0.0


def evaluate_retrieval(queries: list[dict], corpus: list[str]) -> dict:
    """queries: [{query, positive}]. Computes recall@k, MRR, nDCG@10 for the current encoder."""
    corpus_vecs = np.vstack([embed(d) for d in corpus]) if corpus else np.zeros((0, 1))
    mrr, ndcg, hits = 0.0, 0.0, 0
    k = 10
    for q in queries:
        qv = embed(q["query"])
        sims = corpus_vecs @ qv
        order = list(np.argsort(sims)[::-1])
        try:
            rank = next(i for i, idx in enumerate(order) if corpus[idx] == q["positive"])
        except StopIteration:
            continue
        if rank < k:
            hits += 1
            mrr += 1.0 / (rank + 1)
            ndcg += 1.0 / math.log2(rank + 2)
    n = len(queries) or 1
    return {"recall@10": round(hits / n, 3), "mrr": round(mrr / n, 3),
            "ndcg@10": round(ndcg / n, 3), "n_queries": len(queries)}


def leakage_check(train_queries: list[dict], test_queries: list[dict]) -> int:
    """Count test positives that also appear as train positives (leakage)."""
    train_pos = {q["positive"] for q in train_queries}
    return sum(1 for q in test_queries if q["positive"] in train_pos)
