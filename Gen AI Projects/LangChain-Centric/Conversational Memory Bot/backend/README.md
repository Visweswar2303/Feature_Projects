# Conversational Memory Bot — Backend

Compares four conversation-memory strategies (README §4): buffer, summary, entity, vector.
Each builds the context injected into the next turn; vector memory retrieves relevant past
turns. Guardrails: PII scrub before persisting, memory-poisoning (injection) scan, token cap,
session isolation (README §9).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables live Claude answers (else heuristic)
uvicorn app.main:app --reload --port 8000
```

- `POST /session` → `{session_id}`
- `POST /chat {session_id, message, mode}` → `{answer, memory_used, tokens, entities}`; mode ∈ buffer|summary|entity|vector.

Embeddings (vector memory): local `BAAI/bge-small-en-v1.5`.
