# Project 28 — Conditional routing + cycles

Branch on state and loop until a condition — a quality loop that retries a
tagline until it scores well or hits a max-steps guard.

## What it teaches
- Conditional edges + a routing function returning the next node name.
- Cyclic graphs (judge → generate) with a termination guard.
- The 3-way branch: pass / retry / give up.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Raise `THRESHOLD` to 10 and watch it loop until `MAX_STEPS`.
- Make a router return a node name that doesn't exist → see the error (then fix).

## Mastered when…
You can implement a bounded retry loop and a multi-way branch confidently.
