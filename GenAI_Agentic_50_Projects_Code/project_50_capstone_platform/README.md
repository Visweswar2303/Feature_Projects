# Project 50 — GRAND CAPSTONE: a production multi-agent platform

The whole ladder in one deployable system: agentic RAG + LangGraph multi-agent +
guardrails + cost routing + observability, served over FastAPI.

## Modules
- `guardrails.py` — input/injection/PII guards (Project 47).
- `tracing.py` — span recorder + cost table (Project 46).
- `graph.py` — the LangGraph core: retrieve → reason (cheap→strong cascade) →
  write, over your own data (Tiers 3 & 4, Project 48).
- `main.py` — FastAPI service: `/ask`, `/trace/{id}`, `/health` (Project 49).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn main:app --reload --port 8000
```
Then:
```bash
curl -s -X POST localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question":"What does the free tier include?"}'
# -> answer + cost_usd + the nodes that ran; inspect /trace/<id>
```

## Docker
```bash
docker build -t capstone-platform .
docker run -e ANTHROPIC_API_KEY=sk-ant-... -p 8000:8000 capstone-platform
```

## Make it yours (the real assignment)
Do these incrementally — don't big-bang:
1. Swap `CORPUS` in `graph.py` for a real document loader over data you care about.
2. Add human-in-the-loop (Project 31) + checkpointing (Project 30) for risky actions.
3. Add the eval suite (Project 45) and gate deploys on it in CI.
4. Ship real observability (LangFuse) instead of the in-memory tracer.
5. Add auth + rate limiting before public exposure.
6. Write a one-page design doc defending every choice.

## Mastered when…
You can hand someone a URL to a deployed, observable, guard-railed multi-agent
system over your own data — and defend every architectural decision in a design
doc. **That's the whole ladder. You're done.**
