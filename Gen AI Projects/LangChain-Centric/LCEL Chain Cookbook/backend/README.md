# LCEL Chain Cookbook — Backend

Composable `Runnable` patterns (README §3/§4): pipe (`|`), `RunnableParallel`,
`RunnableBranch`, `.with_fallbacks`, `.with_retry`, plus a retrieval node and a RAG recipe.
A dependency-free LCEL-style abstraction mirrors LangChain semantics so it runs offline;
swap for `langchain_core.runnables` in production.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env         # LLM_API_KEY enables live Claude (else echo model)
uvicorn app.main:app --reload --port 8000
```

- `POST /run {recipe, input}` → `{output, latency_ms}`. Recipes: `simple|route|fallback|parallel|rag`.
- `GET /health` lists recipes.
