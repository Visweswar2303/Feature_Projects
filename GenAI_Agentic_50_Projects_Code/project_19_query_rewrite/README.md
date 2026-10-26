# Project 19 — Query rewriting + HyDE

Improve retrieval by rewriting queries (multi-query) and by embedding a
hypothetical answer (HyDE), then compare to plain retrieval.

## What it teaches
- Query transformation / multi-query retrieval with dedup.
- HyDE: embed a drafted answer instead of the raw question.
- Measuring recall gains vs. plain retrieval.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Ask a vague multi-part question and see multi-query/HyDE pull in chunks plain
  search misses.

## Mastered when…
You can show measured recall gains from rewriting/HyDE on hard questions.
