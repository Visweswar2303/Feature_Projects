# Multi-Tenant RAG — Frontend

React + Vite UI: tenant switcher (API key), per-tenant ingest + query. Demonstrates
isolation — ingest as Acme, switch to Globex, and confirm Acme's data never leaks.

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
