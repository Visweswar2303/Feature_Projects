# Table & Semi-Structured RAG — Frontend

React + Vite UI: table viewer, question box with example prompts, a "show SQL" toggle
(the executed query), and the result grid. Demonstrates that answers are computed, not guessed.

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first (seeds a sample revenue table on load).

## ⚠ Windows `&` note
Folder is under `RAG & Knowledge Systems/`; `cmd.exe` treats `&` as a separator and breaks
`npm run dev/build`. Run Vite via Node (`node node_modules/vite/bin/vite.js [build]`).
