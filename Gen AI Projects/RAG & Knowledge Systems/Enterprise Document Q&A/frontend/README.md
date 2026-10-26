# Enterprise Document Q&A — Frontend

React + Vite UI for the backend (`../backend`). Implements the Ask view, citation
panel, refusal/guardrail states, and the retrieval-score trace (README §10c).

## Run

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173  (proxies /api -> backend :8000)
```

Start the backend first (`../backend`, `uvicorn app.main:app --port 8000`).

## ⚠ Windows note — folder name contains `&`

This project lives under `RAG & Knowledge Systems/`. On Windows, `cmd.exe` treats `&`
as a command separator, which breaks npm's script runner (`npm run dev/build`) — it
mis-resolves the path at the `&`. Two fixes:

1. **Invoke Vite via Node directly** (works everywhere):
   ```bash
   node node_modules/vite/bin/vite.js          # dev
   node node_modules/vite/bin/vite.js build    # build
   ```
2. Or copy this project folder to a path without `&`/spaces and use `npm run dev` normally.

`npm install` itself works fine; only the script-runner step is affected.

## Files
- `src/api.js` — fetch client for `/ingest` and `/query`.
- `src/App.jsx` — UI: ingest form, ask box, answer + citations + refusal + trace table.
- `vite.config.js` — dev proxy `/api -> http://localhost:8000`.
