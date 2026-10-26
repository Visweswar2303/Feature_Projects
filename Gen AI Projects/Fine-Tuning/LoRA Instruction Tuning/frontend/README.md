# LoRA Instruction Tuning — Frontend

React + Vite UI: paste training data (instruction | output), set rank/epochs, then see the
data-safety report (dedup / PII / toxic / contamination removed) and a training panel with a
loss-curve bar chart + instruction-following / adapter-size / safety-retention metrics.

## Run
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```
Start the backend on :8000 first.
