# SQL Agent (Text-to-SQL) — Backend

Answers NL questions over a SQLite database: schema linking (retrieve relevant tables),
text-to-SQL, read-only execution, and bounded self-correction on error (README §8).
Guardrails: read-only SELECT enforcement (DML/DDL/stacked queries rejected), row limit,
injection scan, refusal on repeated failure (README §9).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables LLM text-to-SQL (else rule-based)
uvicorn app.main:app --reload --port 8000
```

- `GET /schema` → tables + columns (demo: customers, orders).
- `POST /ask {question}` → `{answer, sql, relevant_tables, result, repaired}`.

Uses built-in `sqlite3` with a seeded demo schema. Embeddings: local `BAAI/bge-small-en-v1.5`.
