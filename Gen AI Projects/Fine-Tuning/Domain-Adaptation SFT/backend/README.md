# Domain-Adaptation SFT — Backend

Adapt a model to a vertical domain and compare SFT vs RAG vs SFT+RAG (README §8). Data-safety
pipeline is real (dedup/PII/toxic/contamination); SFT + comparison are simulated. Domain-safety
guardrails (README §9): out-of-scope refusal and disclaimer injection for high-stakes domains
(legal/medical/finance).

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- `POST /run {train, eval, domain, freshness_sensitive}` → data report + SFT metrics + method comparison.
- `POST /ask {question, domain}` → `{in_scope, refused, disclaimer}` (domain safety behavior).
