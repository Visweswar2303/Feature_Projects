# Output-Parser & Structured Chain — Backend

Schema-constrained extraction into strict Pydantic models with validation and bounded
auto-fix (README §9). Invalid output is repaired up to MAX_REPAIRS times, then rejected
(`valid: false`) rather than returning a guessed object. Target schemas: Invoice, Person.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables live Claude extraction (else simulator)
uvicorn app.main:app --reload --port 8000
```

- `GET /schemas` → schema fields.
- `POST /extract {text, schema_name}` → `{valid, output, repairs, error?}`.
