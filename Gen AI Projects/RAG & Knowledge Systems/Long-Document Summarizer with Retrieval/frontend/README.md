# Long-Document Summarizer — Frontend

React + Vite UI: document input, map-reduce summary with faithfulness/coverage meters,
per-section summaries, and grounded QA with citations.

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first.

## ⚠ Windows `&` note
Folder is under `RAG & Knowledge Systems/`; `cmd.exe` treats `&` as a separator and breaks
`npm run dev/build`. Run Vite via Node (`node node_modules/vite/bin/vite.js [build]`), or copy
the project to a path without `&`.
