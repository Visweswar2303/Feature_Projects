# Freshness-Aware RAG — Frontend

React + Vite UI: question box, answer with a freshness badge and "as of" date, a conflict
panel (when sources disagree), staleness warnings, and dated/trust-scored citations.

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first (seeds conflicting dated sources on load).

## ⚠ Windows `&` note
Folder is under `RAG & Knowledge Systems/`; `cmd.exe` treats `&` as a separator and breaks
`npm run dev/build`. Run Vite via Node (`node node_modules/vite/bin/vite.js [build]`).
