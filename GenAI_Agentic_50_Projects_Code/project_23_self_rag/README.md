# Project 23 — Self-RAG: retrieve-on-demand + groundedness check

The model decides whether to retrieve at all, and verifies its answer is
supported by the evidence, retrying if not.

## What it teaches
- A retrieve-or-not router node.
- A post-generation groundedness check (hallucination gating).
- A bounded loop that retrieves MORE when the answer isn't grounded.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- "What is 2+2?" → skips retrieval.
- "How tall is the Eiffel Tower?" → retrieves + verifies grounding.

## Mastered when…
The system answers simple questions without retrieval and blocks ungrounded
claims on hard ones.
