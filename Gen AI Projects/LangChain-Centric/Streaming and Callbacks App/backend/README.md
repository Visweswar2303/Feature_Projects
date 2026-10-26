# Streaming & Callbacks App — Backend

SSE token streaming with callback-style accounting and mid-stream guardrails (README §8/§9):
token events, cost/token caps that abort mid-stream, content-safety cut, per-client rate limit.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY streams real Claude (else canned stream)
uvicorn app.main:app --reload --port 8000
```

- `GET /stream?message=...` → `text/event-stream`: `token` events, then `done` (tokens, cost) or `aborted` (reason).
- 429 on rate limit; 400 on empty message.
