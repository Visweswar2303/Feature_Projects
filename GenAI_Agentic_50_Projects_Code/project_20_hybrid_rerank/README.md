# Project 20 — Hybrid search + re-ranking

Combine BM25 (keyword) and vector search, fuse with Reciprocal Rank Fusion, then
re-rank with a cross-encoder. All local; no API key.

## What it teaches
- Hybrid retrieval: lexical (BM25) + semantic (vectors).
- Reciprocal Rank Fusion to merge rankings without score calibration.
- Cross-encoder re-ranking of a short candidate list (precision boost).

## Run
```bash
pip install -r requirements.txt
python main.py     # first run downloads two models
```

## Try this
- Ask an acronym/keyword-heavy query (BM25 shines) vs. a paraphrased one (vectors
  shine). Watch the fused + reranked list beat either alone.

## Mastered when…
Hybrid+rerank beats either method alone on your examples, and you can explain
when each signal helps. (Rerank only a short list — reranking is expensive.)
