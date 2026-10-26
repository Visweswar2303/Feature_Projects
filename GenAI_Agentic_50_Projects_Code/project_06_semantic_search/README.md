# Project 6 — Embeddings + semantic search

Turn text into vectors and retrieve the most similar chunks to a query. The
retrieval half of RAG, fully local and free (no API key needed).

## What it teaches
- Embeddings and what they measure (meaning, not keywords).
- Chunking with overlap and smart boundaries.
- FAISS `IndexFlatIP` + `normalize_embeddings=True` → inner product = cosine.
- Top-k retrieval with similarity scores.

## Run
```bash
pip install -r requirements.txt
python main.py          # first run downloads the embedding model (~80MB)
```

## Try this
- Ask "how many sick days?" vs "can I work from home?" — note which chunks win.
- Ask something NOT in the notes and see low scores (foreshadows the "I don't
  know" problem Project 7 solves).
- Change `CHUNK_SIZE` and observe retrieval quality shift.

## Mastered when…
You can explain why normalized inner product equals cosine similarity and tune
chunk size by watching retrieval quality. (Next: Project 7 feeds these chunks to
Claude to actually answer.)
