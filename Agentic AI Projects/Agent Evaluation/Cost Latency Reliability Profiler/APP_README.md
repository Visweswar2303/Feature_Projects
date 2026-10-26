# Cost / Latency / Reliability Profiler — Real App

Real, self-contained FastAPI agent (OpenAI-backed) with real tools.

## Run
```bash
pip install -r requirements.txt
cp .env.example .env     # then edit .env and set OPENAI_API_KEY
bash run.sh              # or run.bat on Windows
# open http://localhost:8000
```

Without a key the app still boots in **mock mode** (deterministic offline
output) so you can see the UI. With `OPENAI_API_KEY` set it uses **real OpenAI
tool-calling** and the real tools in `app/tools.py` (web, python sandbox,
sqlite, filesystem — with safety guards).

See the sibling `README.md` for the full design spec.
