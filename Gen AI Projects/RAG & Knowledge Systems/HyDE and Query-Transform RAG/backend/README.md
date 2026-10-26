# HyDE & Query-Transform RAG — Backend

A research bench comparing query-transformation methods (README §8): HyDE, multi-query,
step-back, and decompose, plus passthrough. Guardrails: injection scan; HyDE-leakage guard
(the hypothetical document is a retrieval key only and is asserted never to appear as evidence).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables real LLM transforms (else heuristic)
uvicorn app.main:app --reload --port 8000
```

- `POST /index [{title, content}]`
- `POST /search {query, transform: none|hyde|multiquery|stepback|decompose}` → results + transform artifacts.
- `POST /compare {query}` → all transforms side by side.

Transforms use Claude when `LLM_API_KEY` is set, else dependency-free heuristics.
Embeddings: local `BAAI/bge-small-en-v1.5` (HyDE retrieves using the hypothetical doc's embedding).
