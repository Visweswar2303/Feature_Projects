# Project 43 — Explore a newer framework (Pydantic-AI) · Deep Walkthrough

> Port the research-brief task to **Pydantic-AI** — a type-first, lightweight
> agent framework with first-class Claude support and validated structured
> results. The real skill isn't Pydantic-AI; it's **learning any new framework
> fast by mapping its primitives onto concepts you already own.**

---

## 1. The mental model

By Tier 5 you've seen enough frameworks that a new one shouldn't mean relearning.
Every agent framework exposes the same four ideas under different names:

| Concept you already own | Pydantic-AI primitive | First met in |
|-------------------------|-----------------------|--------------|
| system prompt + model   | `Agent(model, system_prompt=...)` | Project 1 |
| a tool                  | `@agent.tool_plain` | Projects 8–12 |
| structured output       | `output_type=Brief` | Project 4 |
| the run loop            | `agent.run_sync(prompt)` | Projects 9–10 |

So "learning Pydantic-AI" collapses to filling in that table. Its distinctive
flavour is **type-first**: you declare a Pydantic `BaseModel` as the output type,
and the framework *validates the model's answer into that type* for you — no
manual JSON parsing.

```
   topic ─▶ agent.run_sync("Topic: …")
                   │
          ┌────────▼─────────────────────────────────┐
          │  Agent("anthropic:claude-opus-5-5")       │
          │  system_prompt + run loop (framework-run) │
          │  tool available: word_budget()            │
          └────────┬──────────────────────────────────┘
                   │ model returns data matching output_type
                   ▼
            result.output : Brief(summary=str, key_points=list[str])
                            ← validated, typed, ready to use
```

Note the model-string dialect again: Pydantic-AI uses a **colon** —
`"anthropic:claude-opus-5-5"` — where CrewAI/LiteLLM used a slash
(`anthropic/…`) and AutoGen used a bare id with `api_type="anthropic"`. Same
model, a third naming convention. Collecting these dialects *is* framework
literacy.

---

## 2. Code walkthrough (block by block)

### The structured result type
```python
from pydantic import BaseModel
from pydantic_ai import Agent

class Brief(BaseModel):
    summary: str
    key_points: list[str]
```
- `Brief` is a plain Pydantic model — the **shape you want back**. This is the
  structured-output concept from Project 4, now the *framework's* job to enforce.
- Because it's typed, downstream code gets `brief.summary` (a `str`) and
  `brief.key_points` (a `list[str]`) with real autocomplete and validation — not a
  dict you hope has the right keys.

### The agent
```python
agent = Agent(
    "anthropic:claude-opus-5-5",
    output_type=Brief,
    system_prompt=("Research the user's topic from your knowledge and return a short "
                   "summary plus 3-5 key points."),
)
```
- **`"anthropic:claude-opus-5-5"`** — the colon-prefixed Claude model string.
  Pydantic-AI reads `ANTHROPIC_API_KEY` from the env; you don't build a client.
- **`output_type=Brief` is the lesson.** It tells Pydantic-AI to coerce and
  validate the model's response into a `Brief`. Under the hood this uses Claude's
  structured-outputs / tool machinery, but you never see JSON — you get a typed
  object. If the model's output doesn't fit `Brief`, the framework raises rather
  than handing you garbage.
- `system_prompt` maps 1:1 to the persona you've set since Project 1.
- **The agent is module-level**, created once at import — reused across runs.

### A tool, mapped from Tier 2
```python
@agent.tool_plain
def word_budget(target_words: int) -> str:
    """Return guidance on how long the summary should be."""
    return f"Keep the summary around {target_words} words."
```
- **`@agent.tool_plain`** registers a tool on the agent. "Plain" means the
  function takes no `RunContext` (no shared state/deps) — just plain arguments.
  (Pydantic-AI also has `@agent.tool` for context-aware tools.)
- The **docstring is the tool description** the model reads to decide when to call
  it — same discipline as CrewAI's `@tool` (Project 38). The type hint
  `target_words: int` becomes the tool's input schema automatically.
- **Pydantic-AI runs the tool-call loop for you** — like LangChain's
  `AgentExecutor`. You register the tool; the framework decides when to invoke it
  and feeds the result back into the model. You don't write the loop.

### The run loop
```python
result = agent.run_sync(f"Topic: {topic}. Aim for ~100 words.")
brief: Brief = result.output
print(f"SUMMARY:\n{brief.summary}\n")
print("KEY POINTS:")
for kp in brief.key_points:
    print(f"  - {kp}")
```
- **`agent.run_sync(prompt)`** is the synchronous run entry point — it drives the
  whole loop (model call, any tool calls, validation) and returns a result object.
  (There's also an async `agent.run(...)`.)
- **`result.output` is the validated `Brief`.** The type annotation `brief: Brief`
  isn't decoration — `result.output` genuinely is a `Brief` instance, so
  `brief.summary` and `brief.key_points` are typed field accesses, not dict
  lookups.

### Startup guard
```python
load_dotenv()
if not os.getenv("ANTHROPIC_API_KEY"):
    sys.exit("ERROR: set ANTHROPIC_API_KEY.")
topic = sys.argv[1] if len(sys.argv) > 1 else "why the sky is blue"
```
- The familiar loud-fail guard. **Topic is the first CLI argument**, with a
  default of `"why the sky is blue"`.

---

## 3. Running it

```bash
cd project_43_new_framework
pip install -r requirements.txt     # pydantic-ai, pydantic, python-dotenv

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

# topic is the first CLI argument (optional — has a default)
python main.py "how tides are caused"

# with no argument it falls back to "why the sky is blue"
python main.py
```

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). Illustrative only — wording varies; the
> *structure* (a summary + a bulleted key-points list) is fixed by `output_type`.

```
Pydantic-AI research agent. Topic: 'how tides are caused'

SUMMARY:
Tides are the regular rise and fall of sea level caused mainly by the Moon's
gravity, and to a lesser extent the Sun's. The Moon pulls ocean water toward it,
creating a bulge on the near side and, from inertia, another on the far side;
Earth's rotation moves coastlines through these bulges, producing roughly two
high and two low tides per day. The Sun's alignment with the Moon amplifies
(spring) or dampens (neap) the effect.

KEY POINTS:
  - The Moon's gravitational pull is the primary driver of tides.
  - Two bulges (near side and far side) give ~two high tides daily.
  - The Sun modulates tides into spring and neap cycles.
  - Local geography shapes actual tidal range at a given coast.
```

### What to notice
- Output arrives as a **typed `Brief`**, not raw text — `brief.summary` is a
  string and `brief.key_points` is a genuine Python list you iterate. That
  validation is `output_type=Brief` at work; you wrote *zero* JSON parsing.
- The `~100 words` / "3–5 key points" shaping came from the prompt + system
  prompt; the *type* came from `Brief`. Prompt controls content, type controls
  shape.
- You never wrote a tool-call loop. `word_budget` was *available*; whether the
  model called it is its decision — either way `run_sync` handled the mechanics.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `UserError: Unknown model: anthropic/claude-opus-5-5` | used CrewAI's slash form | Pydantic-AI uses a **colon**: `"anthropic:claude-opus-5-5"` |
| `ModuleNotFoundError: No module named 'pydantic_ai'` | package not installed | `pip install -r requirements.txt` (`pydantic-ai`) |
| `ValidationError` on the result | model returned data that doesn't fit `Brief` | loosen/clarify the schema, or sharpen the system prompt to match `Brief`'s fields |
| `AuthenticationError` / 401 | `ANTHROPIC_API_KEY` unset or wrong | export the key; Pydantic-AI reads it from the env |
| Tool never called | docstring too vague / task doesn't need it | sharpen the docstring; the model calls tools only when it judges them useful |
| Import error on `tool_plain` | older Pydantic-AI API | `pip install -U pydantic-ai`; check its docs for the current tool decorator |

---

## 6. Experiments (make it yours)

1. **Port a different earlier project.** Re-express the supervisor idea (Project
   29) or the research pipeline in Pydantic-AI. Note what's easier (typed output,
   less loop code) and what's harder (less explicit control than LangGraph).
2. **Enrich the schema.** Add `confidence: float` and `sources: list[str]` to
   `Brief` and watch the framework force the model to fill them — structured
   output as a contract that pulls more out of the model.
3. **Swap the framework entirely.** Redo this with the OpenAI Agents SDK or a
   Swarm-style library behind the *same* mapping table. The exercise isn't the
   library — it's proving you can map, not relearn.

## 7. Mastered when…
You can **onboard to a brand-new agent framework in an afternoon** by mapping its
primitives (agent, tool, structured output, run loop) onto patterns you already
own — and you've internalized the three model-string dialects (slash, colon, bare
+ `api_type`) as surface differences over one Claude API. Next: **Project 44**,
the capstone — a router that dispatches each request to the best agent across
*different* frameworks, all behind one unified `run(request) -> str` interface.
