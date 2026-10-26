# Project 45 — Agent evaluation harness (trajectory + outcome)

Evaluate the agent's tool choices (trajectory) AND its final answer (outcome),
as a regression suite that exits non-zero on failure (CI-ready).

## What it teaches
- Trajectory evaluation (right tools, right order) vs. outcome evaluation.
- A gold eval set with expected tools + expected answers.
- Gating CI on agent behavior (process exit code).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py     # exits 0 if all pass, 1 otherwise
```

## Try this
- Break a tool description so the agent stops choosing it, and watch the suite
  fail the trajectory check (not just the answer).

## Mastered when…
A change that breaks tool selection fails your suite automatically.
