# Tool-Calling Assistant — Backend

LLM assistant that selects a typed tool and fills validated arguments (README §4).
Guardrails: Pydantic argument validation, tool allowlist, dangerous-action confirmation,
injection scan (README §9). Tools: calculator (sandboxed), search, db_query, db_delete (dangerous).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables LLM tool selection (else rule-based)
uvicorn app.main:app --reload --port 8000
```

- `POST /assist {message, confirm}` → `{answer, tool_calls, pending_confirmation?}`.
- Dangerous tools return `pending_confirmation`; resend with `confirm=true`.
- `GET /health` lists tools + which are dangerous.
