# Project 9 — Hand-built ReAct agent (multi-tool, no framework)

Several tools, the model chooses and chains them, you own the loop.

## What it teaches
- The ReAct loop with multiple tools and multi-step reasoning.
- Running **all** requested tool calls per turn (not just the first).
- Keeping the full trajectory in `messages`.
- A `MAX_ITERS` guard and a filesystem safety boundary (scratch dir only).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "Read numbers.txt, sum the numbers, and tell me the current time." — watch it
  chain `read_file` → `calculator` → `current_time`.

## Mastered when…
Your agent solves a 3-tool task unaided and you can trace every decision. Keep
this code — Project 10 rebuilds it in LangChain so you can see what's automated.
