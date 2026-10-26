# Project 20 — Hybrid search + re-ranking · Deep Walkthrough

> Keyword search and vector search fail on *different* queries. This project runs
> both, fuses their rankings with Reciprocal Rank Fusion, then re-ranks the short
> candidate list with a cross-encoder so the single best chunk rises to the top.
> **No API key — this is all local retrieval machinery.**

---

## 1. The mental model

Two retrieval signals, two blind spots:

- **BM25** (lexical / keyword): matches exact terms and rare tokens. Great for
  acronyms, codes, names — hopeless at paraphrase ("car" vs "automobile").
- **Vectors** (semantic): match meaning. Great at paraphrase — but can miss a
  critical literal keyword because the overall sentence drifts.

So fuse them, then sharpen:

```
             ┌─ BM25   ranking ─┐
  query ─────┤                  ├─▶ RRF fuse ─▶ top-4 candidates ─▶ cross-encoder rerank ─▶ best
             └─ vector ranking ─┘
             (recall: cast wide)              (precision: score each pair jointly)
```

The retrievers are **bi-encoders**: query and document embedded *separately*,
cheap over the whole corpus but coarse. The **cross-encoder** reads the (query,
document) pair *together* and scores relevance directly — far more accurate, far
more expensive, so you only run it on a short shortlist. Recall wide, then
re-rank precise.

This project uses **rank_bm25** (`BM25Okapi`) for lexical search and
**sentence-transformers** for both the bi-encoder embeddings and the
`CrossEncoder` re-ranker.

---

## 2. Code walkthrough (block by block)

### Imports, models, corpus
```python
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

EMBED_MODEL = "all-MiniLM-L6-v2"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
```
- Two local models and **no `anthropic` import** — notice there's no LLM call
  anywhere in this file. Retrieval quality is a problem you solve *before*
  spending a generation token.
- `RERANK_MODEL` is trained on MS-MARCO (query, passage) relevance — exactly the
  job we re-rank for.

### Reciprocal Rank Fusion
```python
def rrf(rank_lists: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: merge ranked id-lists into one ordering."""
    scores: dict[int, float] = {}
    for lst in rank_lists:
        for rank, doc_id in enumerate(lst):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
    return [doc_id for doc_id, _ in sorted(scores.items(), key=lambda x: -x[1])]
```
- The key trick: RRF combines rankings using **positions, not raw scores**. BM25
  scores and cosine scores live on incompatible scales — you can't just add them.
  Ranks are comparable, so you add reciprocals of rank instead.
- A doc at rank 0 contributes `1/(60+0+1)`; rank 1 gives `1/62`, and so on. The
  constant `k=60` damps the gap so a single list can't dominate. A doc appearing
  high in **both** lists accumulates the most score and wins.

### Building the two indexes
```python
embedder = SentenceTransformer(EMBED_MODEL)
reranker = CrossEncoder(RERANK_MODEL)

doc_vecs = embedder.encode(CORPUS, normalize_embeddings=True)   # vector index

tokenized = [d.lower().split() for d in CORPUS]                 # BM25 index
bm25 = BM25Okapi(tokenized)
```
- Vector side: normalised embeddings so inner product = cosine.
- BM25 side: a deliberately simple **whitespace + lowercase** tokenization. No
  stemming, no stop-word removal — kept minimal so the behaviour is transparent.

### Ranking each signal
```python
qv = embedder.encode([query], normalize_embeddings=True)
vec_scores = (doc_vecs @ qv[0])
vec_rank = list(np.argsort(-vec_scores))

bm25_scores = bm25.get_scores(query.lower().split())
bm25_rank = list(np.argsort(-bm25_scores))
```
- `doc_vecs @ qv[0]` is one matrix-vector product — cosine of the query against
  every doc at once. `np.argsort(-scores)` gives ids in **descending** score
  order (negate, then ascending sort).
- BM25 is scored with the *same* tokenization used to build it — mismatched
  tokenization is a classic silent BM25 bug.

### Fuse → shortlist → re-rank
```python
fused = rrf([list(map(int, vec_rank)), list(map(int, bm25_rank))])[:4]
pairs = [(query, CORPUS[i]) for i in fused]
rerank_scores = reranker.predict(pairs)
reranked = [fused[i] for i in np.argsort(-rerank_scores)]
```
| Line | What it does |
|------|--------------|
| `rrf([...])[:4]` | fuse both rankings, keep only the **top 4** candidates |
| `pairs = [(query, CORPUS[i]) ...]` | build (query, doc) pairs for the cross-encoder |
| `reranker.predict(pairs)` | one joint relevance score per pair |
| `[fused[i] for i in argsort(-scores)]` | re-order the shortlist by those scores |

The `[:4]` is the whole economics of the pattern: re-ranking is expensive, so
you only pay for it on a **short** list the cheap retrievers already narrowed.

### The output
```python
print(f"\n   vector top: {list(map(int, vec_rank[:3]))}")
print(f"   bm25 top:   {list(map(int, bm25_rank[:3]))}")
print(f"   fused:      {fused}")
print(f"   RERANKED:   {reranked}")
print(f"   best -> {CORPUS[reranked[0]]}\n")
```
- Prints all four stages so you can *see* fusion and re-ranking change the order.
  When BM25 and vectors disagree, watch the fused list reconcile them and the
  re-ranker pick the true best.

---

## 3. Running it

```bash
cd project_20_hybrid_rerank
pip install -r requirements.txt       # sentence-transformers, rank-bm25, numpy

python main.py                        # first run downloads TWO models
```
**No `ANTHROPIC_API_KEY` needed** — this project makes zero LLM calls. The first
run downloads the embedder *and* the cross-encoder (~90 MB + ~90 MB); after that
everything is local and offline.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Exact ids depend on the models; the
> *stages* are the point.

```
Loading models (first run downloads them)...
Hybrid search + rerank. Ask a question, or 'quit'.
Try: 'how do keyword search methods rank documents?'

query > how do keyword search methods rank documents?

   vector top: [4, 0, 2]
   bm25 top:   [1, 5, 2]
   fused:      [2, 1, 4, 0]
   RERANKED:   [1, 2, 5, 0]
   best -> BM25 is a bag-of-words ranking function using term frequency and IDF.

query > quit
bye
```

### What to notice
- **Vectors** surfaced FAISS/embeddings docs (ids 4, 0) — semantically "search"-
  ish but off target. **BM25** put the literal match (id 1, "ranking function")
  at the top because the query shares its keywords.
- **Fusion** blends both into one list; the **re-ranker** then promotes id 1 to
  first because, read as a pair, it most directly answers the question.
- Try a **paraphrased** query next ("what maps text to points where nearness
  means similar meaning?") and watch vectors win where BM25 flails — the
  complementary half of the lesson.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| First run stalls | downloading two models | wait once; they're cached locally after |
| `ModuleNotFoundError: rank_bm25` | deps not installed | `pip install -r requirements.txt` |
| BM25 returns all zeros | query terms absent / tokenization mismatch | score with `query.lower().split()`, the same tokenizer used to build the index |
| Re-ranked order looks random | too few candidates, or wrong rerank model | keep a top-k shortlist; use a cross-encoder trained for relevance |
| Hybrid no better than one signal | both signals already agree on this query | test queries that *isolate* each — an acronym vs a paraphrase |
| `IndexError` in `CORPUS[reranked[0]]` | `argsort` indexes into `fused`, not `CORPUS` | re-map via `fused[i]` (as the code does) — never index CORPUS with the argsort position |

---

## 6. Experiments (make it yours)

1. **Sweep the RRF constant.** Try `k=1`, `k=10`, `k=60`, `k=200`. Small `k`
   trusts the top ranks aggressively; large `k` flattens the contribution. Watch
   how the fused order shifts.
2. **Ablate.** Print the ranking from BM25-only, vector-only, fused, and fused+
   rerank for the same query. On which query type does each stage earn its keep?
3. **Grow the shortlist.** Change `[:4]` to `[:2]` and `[:6]`. A longer list gives
   the re-ranker more to fix but costs more cross-encoder calls — find the knee.

## 7. Mastered when…
Hybrid + re-rank beats either method alone on your own examples, and you can say
*which* signal (lexical vs semantic) rescued *which* query — and why you only
re-rank a short list. Next: **Project 21** adds structure to retrieval itself —
the model parses a natural question into a metadata *filter* plus a semantic
query, so you search within year/author/topic, not just by similarity.
