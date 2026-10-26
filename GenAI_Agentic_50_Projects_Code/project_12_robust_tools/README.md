# Project 12 — Robust tools: validation, retries, graceful failure

Make tools production-grade against a deliberately flaky backend (~40% failure).

## What it teaches
- Pydantic-validated tool inputs (reject bad calls with a helpful message).
- Retry with exponential backoff + a per-call timeout.
- Returning errors **as data** (with `is_error: true`) so the model recovers
  instead of the agent crashing.
- Idempotency awareness (don't blindly retry non-idempotent actions).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "Weather in Oslo and Cairo? Compare them." — run several times; the backend
  fails randomly and the agent should still succeed via retries, or report a
  clean failure.
- Raise the failure rate in `_flaky_weather_api` and watch recovery behavior.

## Mastered when…
You can make the backend fail hard and the agent reports a clean failure instead
of a stack trace.
