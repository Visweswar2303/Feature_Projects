# Project 16 — Code-execution agent (sandboxed)

The agent writes Python, runs it, reads the output, and iterates — using Claude's
**server-side** code execution so model-written code never runs in your process.

## What it teaches
- The write-code → run → observe → fix loop.
- Using a managed sandbox instead of local `exec` (the safe default).
- Letting the agent debug its own code across iterations.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "Generate 1000 normal samples (mean 5, sd 2); report mean, median, 95th pct."
- "Parse this CSV string and find the top 3 rows by column B." (paste a CSV)

## ⚠️ Safety
This project uses Anthropic's sandbox on purpose. If you ever execute
model-generated code **locally**, you MUST:
- run in an isolated container (Docker/gVisor), no network,
- cap CPU, memory, and wall-clock time,
- restrict the filesystem to a throwaway scratch dir,
- keep secrets out of the process environment.
Treat all model-generated code as untrusted.

## Mastered when…
The agent solves a data task by writing, running, and fixing its own code — and
you can articulate why local execution needs a sandbox.
