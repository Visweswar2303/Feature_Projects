# Project 5 — Prompt-engineering lab

Make prompting measurable: run the same task under zero-shot, few-shot, and
chain-of-thought, and score accuracy + token cost.

## What it teaches
- Few-shot and chain-of-thought prompting, side by side.
- The **eval mindset**: change one variable, measure, compare with a table.
- Parsing a tagged final answer (`ANSWER: <n>`) so scoring is automatic.
- The accuracy-vs-cost trade-off (CoT is usually more accurate but pricier).

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Add harder problems to `DATASET` and watch the gap between strategies widen.
- Add a 4th strategy (e.g. "explain then answer") and compare.

## Mastered when…
You can show, with numbers, where few-shot/CoT help and where they just burn
tokens. This eval harness is a tiny preview of Project 26 (RAGAS) and Project 45
(agent evaluation).
