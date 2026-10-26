# Project 3 — Streaming responses + a typing UI

Stream tokens as they generate instead of waiting for the full reply.

## What it teaches
- The streaming API and its event model (`stream.text_stream`, `get_final_message()`).
- Why you must **accumulate** deltas even while printing them (to save to history).
- `flush=True` is what makes output actually appear streamed in a terminal.
- Clean cancellation of a stream with Ctrl-C.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Ask for a long answer and watch it type out.
- Press Ctrl-C mid-answer — the turn is dropped cleanly, chat continues.

## Mastered when…
You can name the main stream events and reconstruct the full message from deltas.
This event-handling is the foundation for watching agent tool calls later (Tier 4).
