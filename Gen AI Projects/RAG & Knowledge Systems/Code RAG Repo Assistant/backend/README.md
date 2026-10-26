# Code RAG Repo Assistant — Backend

Answers questions over source code with AST-aware symbol chunking (Python `ast`), a
symbol/caller index for structural queries, and hybrid retrieval (README §8). Guardrails:
secret redaction in retrieved + generated code, injection scan, refusal on unknown symbols.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # set LLM_API_KEY for NL code answers (optional)
uvicorn app.main:app --reload --port 8000
```

- `POST /ingest {path, source}` → AST-parses symbols + records call references.
- `POST /ask {question}` → hybrid retrieval + grounded answer with `path:line` citations.
- `GET /symbol/{name}` → definitions + callers.

Secret scan redacts common key/token/password shapes. Embeddings: local `BAAI/bge-small-en-v1.5`.
