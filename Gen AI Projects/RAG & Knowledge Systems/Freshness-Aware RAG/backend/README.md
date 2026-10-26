# Freshness-Aware RAG — Backend

Blends recency and source trust: ranks by `sim × trust × exp(-λ·age_days)`, detects
conflicting facts across sources (prefers newest-trusted), and gates stale answers
(README §8/§9). Trust-floor drops low-credibility sources; injection scan on the query.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

- `POST /ingest {content, source, trust, effective_date}` (date = YYYY-MM-DD).
- `POST /ask {question}` → `{answer (with "as of" date), freshness, warnings, conflicts, citations}`.

Tunables in `.env`: `DECAY_LAMBDA`, `FRESHNESS_THRESHOLD_DAYS`, `TRUST_FLOOR`.
Embeddings: local `BAAI/bge-small-en-v1.5`.
