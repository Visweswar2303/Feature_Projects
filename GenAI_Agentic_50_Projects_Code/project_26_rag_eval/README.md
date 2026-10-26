# Project 26 — RAG evaluation harness

Measure RAG objectively: faithfulness, answer relevance, context precision — via
an LLM-as-judge (the idea behind RAGAS), self-contained so it always runs.

## What it teaches
- RAG metrics and the LLM-as-judge pattern.
- Building a small gold eval set.
- Comparing pipeline variants (k=1 vs k=3) with a scorecard.
- Reading faithfulness AND relevance together.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Exercise: swap in RAGAS
Uncomment `ragas` + `datasets` in requirements and rebuild the scoring with the
`ragas` library's metrics. Compare its numbers to this hand-rolled judge.

## Mastered when…
You can rank your Tier 3 pipelines with metrics and justify the choice. **You now
evaluate, not guess — essential for the multi-agent tiers and Project 45.**
