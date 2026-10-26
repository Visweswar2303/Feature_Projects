# Project 6 — Embeddings + Semantic Search · Deep Walkthrough

> Turn text into vectors and find the chunks most similar to a query. This is the
> **retrieval** half of RAG — no generation yet. Everything runs locally and
> free; you learn why normalized inner product equals cosine similarity.

---

## 1. The mental model

An **embedding** maps a piece of text to a point in high-dimensional space
(here, 384 dimensions) where *distance means meaning* — texts about similar
things land near each other, regardless of shared keywords. Search becomes
geometry: embed the query, find the nearest chunks.

```
   NOTES ──▶ chunk_text ──▶ ["Annual leave...", "Sick leave...", ...]
                                 │  model.encode(normalize=True)
                                 ▼
                         unit vectors (384-dim)  ──▶ FAISS IndexFlatIP
                                                           ▲
   query "how many sick days?" ──▶ encode(normalize) ──────┘ index.search(k=3)
                                                           │
                                                           ▼
                              top-3 chunks + similarity scores
```

The key identity: when both vectors are **unit length** (normalized), their
**inner product equals cosine similarity**. So an inner-product index on
normalized vectors *is* a cosine-similarity search — exact, and cheap.

**No API key needed.** This project uses only local models.

---

## 2. Code walkthrough (block by block)

### Imports & config
```python
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

EMBED_MODEL = "all-MiniLM-L6-v2"   # small, fast, 384-dim
CHUNK_SIZE = 240      # characters
CHUNK_OVERLAP = 40    # characters repeated between adjacent chunks
```
- No `anthropic`, no `dotenv` — nothing talks to the cloud. `sentence-transformers`
  provides the embedding model; `faiss` is the vector index; `numpy` holds the
  arrays.
- `all-MiniLM-L6-v2` is a well-known small embedding model: fast, ~80MB,
  384-dimensional output. **Downloaded automatically on first run** and cached
  locally; later runs are offline-fast.

### The notes (stand-in corpus)
```python
NOTES = """
Annual leave: employees get 20 paid days per year. ...
Sick leave: 10 paid sick days per year. ...
Remote work: up to 3 days per week from home ...
Expenses: submit receipts within 30 days. ...
Equipment: a laptop refresh is available every 3 years. ...
"""
```
- A tiny company-policy document. Swap it for the text of your own `.txt`/`.md`
  files to search your real notes.

### Chunking — overlap and boundaries
```python
def chunk_text(text, size, overlap) -> list[str]:
    text = " ".join(text.split())            # normalize whitespace
    chunks, start, step = [], 0, size - overlap
    while start < len(text):
        end = min(start + size, len(text))
        boundary = max(text.rfind(". ", start, end), text.rfind(" ", start, end))
        if boundary > start and end < len(text):
            end = boundary + 1
        chunks.append(text[start:end].strip())
        start += step
    return [c for c in chunks if c]
```
- `" ".join(text.split())` collapses all runs of whitespace/newlines into single
  spaces so chunk lengths are predictable.
- **Overlap**: `step = size - overlap`, so each chunk starts `overlap` characters
  before the previous one ended. This keeps a sentence that straddles a boundary
  retrievable from *either* chunk instead of being split and lost.
- **Boundary trimming**: rather than cut mid-word, it backs `end` up to the last
  `". "` or space in the window — chunks end on a sentence or word boundary where
  possible. (It won't trim the final chunk, guarded by `end < len(text)`.)

| Parameter | Effect of raising it |
|-----------|----------------------|
| `CHUNK_SIZE` | bigger chunks = more context per hit, but fuzzier/less precise matches |
| `CHUNK_OVERLAP` | more redundancy at boundaries = fewer split-sentence misses, more chunks to store |

### Building the index
```python
    model = SentenceTransformer(EMBED_MODEL)
    chunks = chunk_text(NOTES, CHUNK_SIZE, CHUNK_OVERLAP)

    embeddings = model.encode(chunks, normalize_embeddings=True)
    dim = embeddings.shape[1]

    index = faiss.IndexFlatIP(dim)
    index.add(np.asarray(embeddings, dtype="float32"))
```
- `model.encode(..., normalize_embeddings=True)` returns **unit vectors**. This is
  the crucial flag — it's what makes inner product equal cosine similarity.
- `dim = embeddings.shape[1]` is 384 for this model; the index is sized to match.
- `IndexFlatIP` = exact, brute-force **I**nner-**P**roduct search. "Flat" means no
  approximation — fine for a few chunks. FAISS wants `float32`, hence the cast.

### The search loop
```python
        q_vec = model.encode([query], normalize_embeddings=True)
        scores, ids = index.search(np.asarray(q_vec, dtype="float32"), k=3)

        for rank, (score, idx) in enumerate(zip(scores[0], ids[0]), start=1):
            print(f"  #{rank}  score={score:.3f}")
            print(f"       {chunks[idx]}\n")
```
- The query is embedded with the **same model and the same `normalize=True`** —
  query and documents must live in the same normalized space to be comparable.
- `index.search(vec, k=3)` returns parallel arrays: `scores[0]` (cosine
  similarities, higher = more similar) and `ids[0]` (row indices into `chunks`).
  `zip` pairs them; `chunks[idx]` recovers the original text for each hit.
- Scores range roughly 0–1 here; a genuinely unrelated query produces visibly
  **low** top scores — foreshadowing the "I don't know" problem Project 7 solves.

---

## 3. Running it

```bash
cd project_06_semantic_search
pip install -r requirements.txt

python main.py
```

**No `ANTHROPIC_API_KEY` is required** — this project never calls the API. The
**first run downloads the embedding model** (`all-MiniLM-L6-v2`, ~80MB) and may
take a moment; it's cached, so later runs start quickly and work offline. Then
type queries at the `query >` prompt; `quit` / `exit` / `q` leaves.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Exact scores depend on the model weights;
> the *ranking* is the point.

```
Loading embedding model 'all-MiniLM-L6-v2' (first run downloads it)...
Split notes into 4 chunks.

Ask questions about the notes (or 'quit'). Returns the top-3 chunks.

query > how many sick days do I get?

  #1  score=0.612
       Sick leave: 10 paid sick days per year. A doctor's note is required after
       three consecutive sick days.

  #2  score=0.241
       Annual leave: employees get 20 paid days per year. Unused days carry over,
       up to a maximum of 5, into the next year.

  #3  score=0.188
       Remote work: up to 3 days per week from home with manager approval. ...

query > what is the parking policy?

  #1  score=0.104
       Expenses: submit receipts within 30 days. ...
  ...

query > quit
bye
```

### What to notice
- "how many sick days?" ranks the **sick leave** chunk first with a clearly
  higher score, even though the query word "sick" matches many chunks — it's
  matching *meaning*, not keywords.
- The off-topic "parking policy?" query returns top scores that are all **low**
  — the corpus has no good match. There's no refusal here; Project 7 adds one on
  top of exactly this signal.
- "Split notes into 4 chunks" reflects `CHUNK_SIZE`/`CHUNK_OVERLAP`; change them
  and the chunk count (and retrieval quality) shifts.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| First run hangs / slow | downloading the ~80MB model | wait once; it's cached for later runs |
| `OSError` / download fails | no internet on first run | run once online to cache the model, then it works offline |
| `ModuleNotFoundError: faiss` | wrong FAISS package | install `faiss-cpu` (per `requirements.txt`), not `faiss` |
| All scores look similar / poor | `CHUNK_SIZE` too large, chunks too broad | lower `CHUNK_SIZE` so each chunk is one topic |
| `AssertionError`/dtype error in `index.add` | passed `float64` to FAISS | cast with `np.asarray(..., dtype="float32")` (already done) |
| Query seems to ignore meaning | forgot `normalize_embeddings=True` somewhere | normalize **both** docs and query, or scores aren't cosine |

---

## 6. Experiments (make it yours)

1. Ask "how many sick days?" and then "can I work from home?" — note which chunk
   wins each and how the top scores differ. Then ask something **not** in the
   notes and watch all scores drop (the gap Project 7 turns into a refusal).
2. Change `CHUNK_SIZE` to `80` and then `400` and re-ask the same query — observe
   how tiny chunks are precise but context-poor, and big chunks are the reverse.
3. Replace `NOTES` with the text of one of your own files and search it. Then
   bump `k` from 3 to 5 in `index.search` to see more (and progressively weaker)
   hits.

## 7. Mastered when…
You can explain **why normalized inner product equals cosine similarity** and
tune chunk size by watching retrieval quality — and you recognize low top scores
as "nothing here matches." Next: **Project 7** feeds these retrieved chunks to
Claude so it actually *answers* the question — grounded, cited, and able to
refuse when the docs don't cover it.
