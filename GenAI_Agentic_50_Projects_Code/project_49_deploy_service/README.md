# Project 49 — Deploy an agent as a service

Ship an agent behind a FastAPI streaming (SSE) API with per-session memory, a
minimal web UI, and a Dockerfile.

## What it teaches
- FastAPI + Server-Sent Events streaming endpoints.
- Session management (map session_id → history).
- Containerization; secrets injected at runtime, not baked in.
- Health checks.

## Run locally
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn main:app --reload --port 8000
# open http://localhost:8000
```

## Run in Docker
```bash
docker build -t agent-service .
docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 agent-service
```

## Production notes
- Use Redis/DB (or a LangGraph checkpointer, Project 30) for durable sessions.
- Add auth + rate limiting before exposing publicly.
- Keep async handlers non-blocking.

## Mastered when…
Someone else can `docker run` your agent and chat with it live over the network.
