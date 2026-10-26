# Project 34 — Debate / critic-generator multi-agent

A proposer and a skeptic debate toward a better answer, with a judge deciding
convergence. Adversarial collaboration improves quality.

## What it teaches
- Multi-agent debate with adversarial roles.
- Convergence criteria via a judge agent.
- Reflection (Project 13) lifted to the multi-agent level.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- A genuinely debatable question ("microservices vs monolith?").
- Compare the final answer to a single-shot answer to the same question.

## Mastered when…
Debate measurably improves answers on hard reasoning vs. a single agent — watch
for sycophancy (agreeing too fast) and bound the rounds.
