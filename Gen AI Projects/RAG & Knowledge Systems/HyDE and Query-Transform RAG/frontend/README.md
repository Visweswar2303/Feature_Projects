# HyDE & Query-Transform RAG — Frontend

React + Vite UI: transform picker, a transformed-query viewer (shows the HyDE hypothetical
doc / paraphrases / step-back question / sub-questions), retrieved real docs, and a
compare-all-transforms view.

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first (it seeds a small corpus on load).

## ⚠ Windows `&` note
Folder is under `RAG & Knowledge Systems/`; `cmd.exe` treats `&` as a separator and breaks
`npm run dev/build`. Run Vite via Node (`node node_modules/vite/bin/vite.js [build]`).
