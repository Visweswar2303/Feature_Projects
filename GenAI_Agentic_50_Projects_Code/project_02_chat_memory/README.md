# Project 2 — Multi-turn chat with your own memory buffer

Build real conversation memory by owning the `messages` list yourself, and learn
why context is finite by adding token-budget trimming.

## What it teaches
- The API is **stateless** — you resend the whole history every turn.
- Memory = a list you manage; you must append the **assistant** reply too.
- Counting tokens with the dedicated `count_tokens` endpoint (not `len//4`).
- Trimming oldest turns when the history exceeds a budget, keeping valid
  alternation (first message must be `user`).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```
Commands inside the chat: `/reset`, `/tokens`, `quit`.

## Try this
- Tell it your name, chat a while, then ask "what's my name?" — it remembers.
- Keep chatting until you see `[trimmed ...]`, then ask about the earliest thing
  you said — watch memory degrade gracefully instead of crashing.
- Lower `TOKEN_BUDGET` to force trimming sooner.

## Mastered when…
Your bot holds context across many turns and trims instead of erroring when the
window fills. (Next: Project 3 streams these replies token-by-token.)
