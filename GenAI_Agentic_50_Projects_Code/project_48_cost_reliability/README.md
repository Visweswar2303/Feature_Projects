# Project 48 — Cost & reliability engineering

Make the system cheap and resilient: prompt caching, a semantic response cache, a
cheap→strong model cascade, and provider fallback.

## What it teaches
- **Prompt caching** for a stable system/context prefix (watch `cache_read`).
- A **semantic cache**: reuse answers for near-identical questions.
- A **cascade**: cheap model first, escalate to strong only when unsure.
- Fallback to the strong model on provider error.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Ask the same question twice → second time hits the semantic cache (no API call).
- Ask a hard/ambiguous question → watch it escalate to the strong model.
- Watch `cache_read` tokens rise on repeated calls (prompt caching working).

## Mastered when…
You cut cost with caching+routing while keeping quality, and the system survives
a simulated provider error.
