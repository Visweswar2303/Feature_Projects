# Hybrid Search Engine — Backend

Pure retrieval service (README §7). BM25 + dense (sentence-transformers) with RRF or
weighted fusion and approximate cross-encoder rerank. No LLM key needed.

## Run
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # (bash: source .venv/Scripts/activate)
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- `POST /index {documents:[{id,content,metadata}]}`
- `POST /search {query, mode: hybrid|dense|lexical, fusion:{method: rrf|weighted}, rerank, filters}`
- `POST /compare {query}` → all three modes side by side.

Embeddings use `BAAI/bge-small-en-v1.5` locally (first run downloads it); falls back to a
hashed vector if unavailable. `/health` reports the active mode.
