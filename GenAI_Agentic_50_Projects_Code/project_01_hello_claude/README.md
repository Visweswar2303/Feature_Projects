# Project 1 — Hello Claude

A one-call CLI assistant. The smallest possible real GenAI app.

## What it teaches
- The Messages API request shape: `model`, `system`, `messages`, `max_tokens`.
- `system` (persona/constraints) vs. `user` roles.
- The response is a **list of content blocks**, not a string — you iterate to get text.
- Reading `response.usage` and `response.stop_reason` so cost/truncation are visible.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...   # or copy ../.env.example to .env
python main.py
```

## Try this
- Ask something long and watch `stop=max_tokens` when it truncates; raise `max_tokens`.
- Change `SYSTEM_PROMPT` and see how the persona changes every answer.

## Mastered when…
You can explain, without looking, what each request field does and why
`response.content` is a list.
