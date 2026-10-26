# Table & Semi-Structured RAG — Backend

Answers numeric/aggregate questions over tables by finding the right table (summary-embedding
retrieval) and translating the question to SQL that is **executed** on an in-memory SQLite DB
(README §8) — numbers come from execution, never from the model. Guardrails: read-only SELECT
enforcement (SQL parsed, DDL/DML/stacked queries rejected), injection scan, relevance-floor refusal.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables LLM text-to-SQL (else rule-based)
uvicorn app.main:app --reload --port 8000
```

- `POST /ingest {name, columns, rows, caption}` → loads a table into SQLite + summary index.
- `POST /ask {question}` → find table → text-to-SQL → execute → `{answer, sql, result}`.

Uses Python's built-in `sqlite3` (no external DB). Embeddings: local `BAAI/bge-small-en-v1.5`.
