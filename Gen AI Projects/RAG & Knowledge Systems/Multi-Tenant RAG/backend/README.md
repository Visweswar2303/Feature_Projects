# Multi-Tenant RAG — Backend

One RAG service, many tenants, strict isolation. Tenant is resolved from the `X-API-Key`
header (never the request body); a mandatory tenant filter is applied inside the retriever,
and results are asserted in-tenant (README §8/§9). Per-tenant rate limiting; injection /
cross-tenant-attempt scan.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Demo API keys: `key-acme` → `tenant_acme`, `key-globex` → `tenant_globex`.

- `POST /ingest {title, content}` with header `X-API-Key` → indexes into that tenant.
- `POST /query {question}` with header `X-API-Key` → answers from that tenant's data only.

401 on missing/invalid key; 429 on rate limit; 422 on cross-tenant/injection attempts.
Embeddings: local `BAAI/bge-small-en-v1.5`.
