# Enterprise Document Q&A — Backend

Self-contained FastAPI backend implementing the design in `../README.md`:
hybrid retrieval (BM25 + dense) → RRF fusion → cross-encoder re-rank → grounded
generation → output guardrails (grounding, citation, PII, refusal).

This project is fully independent — no code shared with other projects.

## Quick start

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # add your LLM_API_KEY (optional; falls back to extractive mode)
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000/docs for the interactive API.

## Design notes
- **No external vector DB required to run**: uses an in-process NumPy cosine index + an
  in-process BM25 so the app runs out-of-the-box. Swap `app/retrieval.py` for Qdrant/pgvector
  in production (interfaces kept small).
- **LLM optional**: if `LLM_API_KEY` is unset, generation falls back to an extractive answer
  built from the top re-ranked chunks, so the whole pipeline (and guardrails) still works offline.
- **Guardrails** live in `app/guardrails.py` and run on both the query (input) and the answer (output).
