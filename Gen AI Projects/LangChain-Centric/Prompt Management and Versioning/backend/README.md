# Prompt Management & Versioning — Backend

Versioned prompt registry with injection-safe rendering and A/B assignment (README §4/§9).
User-provided variable values are escaped and delimited (`<<...>>`) so they can't break the
template or inject into the instruction region; A/B is sticky per key with metric recording.

## Run
```bash
cd backend
python -m venv .venv && source .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- `POST /prompts {name, template, author}` → new version · `GET /prompts/{name}` → versions.
- `POST /render {name, version?, variables}` → injection-safe rendered prompt + warnings.
- `POST /ab {name, key}` → sticky version · `POST /metric` + `GET /ab-report/{name}`.

No LLM key needed — this is a prompt-ops service.
