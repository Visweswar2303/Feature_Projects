# Project 4 — Structured output: prompt → validated JSON

Force the model to return data your code can trust: a typed Pydantic object,
validated, with a bounded retry on failure.

## What it teaches
- **Structured outputs** via `output_config.format` (JSON-schema constrained).
- Generating the schema straight from a Pydantic model.
- Always **validate** the result (`model_validate_json`) — the skill that makes
  tool use and every agent reliable.
- A bounded retry loop that feeds the validation error back to the model.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py
```

## Try this
- Mangle `SAMPLE_TEXT` (remove the total, add noise) and see it still extract.
- Add a required field the text doesn't contain and watch the retry loop.
- Note: structured outputs is **not** a substitute for validation — keep the
  Pydantic check.

## Mastered when…
You get a validated typed object back reliably and the failure path is bounded.
This is the backbone of tool calling (Project 8) and every agent after it.
