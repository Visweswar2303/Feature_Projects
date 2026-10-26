# Code RAG Repo Assistant — Frontend

React + Vite UI: code ingest (AST parse), code Q&A with `path:line` citations and syntax
blocks, a secret-redaction indicator, and a symbol lookup panel (definitions + callers).

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first.

## ⚠ Windows `&` note
Folder is under `RAG & Knowledge Systems/`; `cmd.exe` treats `&` as a separator and breaks
`npm run dev/build`. Run Vite via Node (`node node_modules/vite/bin/vite.js [build]`).
