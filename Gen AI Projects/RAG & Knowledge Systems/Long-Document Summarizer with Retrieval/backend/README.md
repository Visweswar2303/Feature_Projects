# Long-Document Summarizer — Backend

Hierarchical (parent/child) chunking, small-to-big retrieval with MMR, map-reduce
summarization, and grounded QA (README §8). Faithfulness + coverage guardrails.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # set LLM_API_KEY for live Claude summaries (optional)
uvicorn app.main:app --reload --port 8000
```

- `POST /ingest {text}` → builds parent/child hierarchy.
- `POST /summarize` → map-reduce summary + per-section summaries + faithfulness/coverage.
- `POST /ask {question}` → small-to-big retrieval + grounded answer with citations.

Embeddings: local `BAAI/bge-small-en-v1.5` (hashed fallback if unavailable).
Generation: live Claude when `LLM_API_KEY` set, else extractive lead-sentence fallback.
