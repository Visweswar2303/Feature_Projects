# Conversational RAG Chatbot — Frontend

React + Vite chat UI: streaming-style turn bubbles, a "show rewritten query" toggle
(transparency on follow-up resolution), citation chips, and refusal/guardrail states.
Seeds a small KB and opens a session on load.

## Run
```bash
cd frontend
npm install
node node_modules/vite/bin/vite.js      # dev → http://localhost:5173
```
Start the backend on :8000 first. Try: ask "What is the refund window?", then "and for enterprise?".

## ⚠ Windows `&` note
Folder is under `RAG & Knowledge Systems/`; `cmd.exe` treats `&` as a separator and breaks
`npm run dev/build`. Run Vite via Node (`node node_modules/vite/bin/vite.js [build]`).
