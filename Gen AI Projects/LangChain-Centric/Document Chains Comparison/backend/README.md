# Document Chains Comparison — Backend

Compares four document-combination strategies (README §4): stuff, map-reduce, refine,
map-rerank. Returns output + stats (llm_calls, tokens, latency). Guardrails: context-overflow
routing (stuff → map-reduce when over the token budget), injection scan on document content.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables live summaries (else extractive)
uvicorn app.main:app --reload --port 8000
```

- `POST /combine {docs, chain, query}` → one chain + stats.
- `POST /compare {docs, query}` → all four side by side.
