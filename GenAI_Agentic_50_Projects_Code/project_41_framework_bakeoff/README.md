# Project 41 — Framework bake-off: same task, three stacks

One task (research + short brief) built in LangGraph, CrewAI, and AutoGen, run on
the same input and scored on quality / latency. The centerpiece of Tier 5.

## Files
- `impl_langgraph.py`, `impl_crewai.py`, `impl_autogen.py` — the three builds,
  readable side by side.
- `main.py` — runs all three and prints a scorecard (LLM-judge + latency).

## What it teaches
- Comparative analysis across frameworks.
- Fair comparison: same model, same task, same judge.
- Judging quality AND cost/latency AND dev-effort (lines of code).

## Run
```bash
pip install -r requirements.txt   # installs all three frameworks
export ANTHROPIC_API_KEY=sk-ant-...
python main.py "the basics of how vaccines work"
```
(If one framework's install fails in your env, the bake-off still runs the others
and marks the failing one as an error row.)

## Mastered when…
You can recommend a framework for a given problem with evidence, not preference.
