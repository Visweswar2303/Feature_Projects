# Project 7 — Minimal RAG with citations

Join retrieval (Project 6) to generation: retrieve relevant chunks, stuff them in
the prompt, answer **only** from them, and cite the sources.

## What it teaches
- The full RAG pipeline: retrieve → augment prompt → generate.
- Grounding: instruct the model to answer only from context.
- A "I don't know" escape hatch to prevent confident hallucination.
- Source tagging + citations.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Ask "how many sick days?" — get a cited answer.
- Ask "what's the parking policy?" — it should refuse (not in the notes).
- Remove the refusal instruction from `system` and watch it start hallucinating.

## Mastered when…
The bot refuses when the docs don't cover a question, and every claim traces to a
chunk. This is plain RAG; Tier 3 makes retrieval *agentic* (the model decides how
to retrieve, grades relevance, and self-corrects).
