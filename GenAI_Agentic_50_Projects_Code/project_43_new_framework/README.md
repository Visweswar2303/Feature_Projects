# Project 43 — Explore a newer framework (Pydantic-AI)

Port the research-brief task to Pydantic-AI — a type-first, lightweight agent
framework — by mapping it onto concepts you already own.

## What it teaches
- Framework literacy: map new primitives to known ones (agent, tool, structured
  output, run loop).
- Type-first agents with validated structured results.
- Rapid onboarding to an unfamiliar framework.

## Mapping
| Pydantic-AI | You already learned it in |
|-------------|---------------------------|
| `Agent(model, system_prompt=...)` | system prompt (P1) |
| `@agent.tool_plain` | tools (P8–P12) |
| `output_type=Brief` | structured output (P4) |
| `agent.run_sync(...)` | the run loop (P9–P10) |

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python main.py "how tides are caused"
```

## Try this
- Port a different earlier project (e.g. the supervisor idea) and note what's
  easier/harder than LangGraph.
- If you prefer, swap in another new framework (OpenAI Agents SDK, a Swarm-style
  lib) — the exercise is the same: map, don't relearn.

## Mastered when…
You can onboard to a brand-new agent framework in an afternoon by mapping it to
patterns you own.
