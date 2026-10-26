# QLoRA on Consumer GPU — Frontend

React + Vite UI: set model size / GPU VRAM / bits, then see the VRAM breakdown with a
fits/OOM badge, the 4-bit-vs-fp16 quality comparison, and warnings. Try 7B/12GB (fits) vs
70B/12GB (OOM).

## Run
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```
Start the backend on :8000 first.
