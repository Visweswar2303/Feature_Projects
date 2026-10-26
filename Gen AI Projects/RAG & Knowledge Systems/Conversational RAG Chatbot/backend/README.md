# Conversational RAG Chatbot — Backend

Multi-turn RAG with query rewriting (condense follow-up → standalone), session memory,
hybrid retrieval, and grounded answers (README §8). Multi-turn guardrails: injection scan
(incl. history poisoning), PII scrub before persisting memory, history truncation, session
isolation (README §9).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # set LLM_API_KEY for live Claude rewrite+generation (optional)
uvicorn app.main:app --reload --port 8000
```

- `POST /ingest {title, content}` · `POST /session` → `{session_id}`
- `POST /chat {session_id, message}` → `{answer, rewritten_query, citations, refused}`
- `DELETE /session/{id}`

Embeddings: local `BAAI/bge-small-en-v1.5`. Rewrite+generation: live Claude when
`LLM_API_KEY` set, else heuristic rewrite + extractive answer.
