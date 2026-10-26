# Project 30 — Checkpointing + persistence (durable agents)

Add a SQLite checkpointer so a graph can pause, persist, and resume — surviving
crashes. No API key needed (pure graph mechanics).

## What it teaches
- Checkpointers and thread/session state (`thread_id`).
- Resuming from the last checkpoint instead of restarting.
- Inspecting saved state with `graph.get_state(config)`.

## Run
```bash
pip install -r requirements.txt
python main.py mythread     # runs and checkpoints
python main.py mythread     # SAME id → resumes from saved state
python main.py other        # a different thread starts fresh
```

## Try this
- Delete `checkpoints.sqlite` to reset all threads.
- Add a `time.sleep` + Ctrl-C mid-run, then re-run the same thread.

## Mastered when…
You can stop an agent and resume it exactly where it left off. This is the
prerequisite for human-in-the-loop (Project 31).
