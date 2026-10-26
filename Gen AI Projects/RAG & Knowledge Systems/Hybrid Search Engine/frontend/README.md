# Hybrid Search Engine — Frontend

React + Vite UI: search box, mode toggle (hybrid/dense/lexical), fusion + rerank
controls, per-result score chips, and a compare-all-modes view (README §10c).

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first.

## ⚠ Windows `&` note
This folder is under `RAG & Knowledge Systems/`. `cmd.exe` treats `&` as a separator, which
breaks `npm run dev/build` (path mis-resolves at the `&`). Run Vite via Node directly
(`node node_modules/vite/bin/vite.js [build]`) or copy the project to a path without `&`.
