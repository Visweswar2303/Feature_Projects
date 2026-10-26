# Domain-Adaptation SFT — Frontend

React + Vite UI: pick a domain + freshness toggle to compare base/SFT/RAG/SFT+RAG accuracy
(bar chart, best highlighted), plus a domain-safety ask box showing scope refusal and
high-stakes disclaimers.

## Run
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```
Start the backend on :8000 first. Try an off-topic question (e.g. pizza) in legal domain → refused.
