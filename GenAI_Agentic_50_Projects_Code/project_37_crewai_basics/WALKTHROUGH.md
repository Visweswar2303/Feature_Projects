# Project 37 — CrewAI basics: role-based agents & tasks · Deep Walkthrough

> Three role-defined agents (researcher → writer → editor) run sequential tasks,
> each task's output feeding the next. Your first taste of a *declarative* agent
> framework: you describe roles and tasks, CrewAI runs the loop.

---

## 1. The mental model

In Tier 4 (LangGraph) you built orchestration by hand: a state object, nodes,
and edges you wired yourself. **CrewAI flips the altitude.** You don't write the
loop — you *declare* a cast of role-players and a to-do list, and CrewAI drives
them.

Two primitives carry the whole model:
- An **`Agent`** is a persona: a `role`, a `goal`, and a `backstory`. Those three
  strings become its system prompt. It is *who* does the work.
- A **`Task`** is a unit of work: a `description` + an `expected_output`,
  assigned to an agent. It is *what* gets done.

A **`Crew`** binds agents + tasks together with a **`Process`**. With
`Process.sequential`, tasks run top to bottom and **each task's output is
appended to the context of the next** — the research becomes the writer's input,
the draft becomes the editor's input.

```
   topic ─▶ ┌───────────┐   facts   ┌───────────┐   draft   ┌───────────┐  final
            │ Researcher │ ────────▶ │  Writer   │ ────────▶ │  Editor   │ ─────▶
            │ Task 1     │           │  Task 2   │           │  Task 3   │
            └───────────┘           └───────────┘           └───────────┘
              role/goal/              role/goal/              role/goal/
              backstory               backstory               backstory

   Process.sequential: tasks run in order; output of each chains forward.
```

CrewAI talks to Claude through **LiteLLM** (a provider-abstraction layer), so the
model is named with a **provider-prefixed string** — `"anthropic/claude-opus-5-5"` —
and the key is read from `ANTHROPIC_API_KEY` automatically. This is the key
difference from the raw `anthropic` SDK you used earlier: you never construct a
client.

---

## 2. Code walkthrough (block by block)

### Imports & the model string
```python
from crewai import Agent, Crew, Process, Task
from dotenv import load_dotenv

LLM = "anthropic/claude-opus-5-5"
```
- `Agent`, `Task`, `Crew`, `Process` are the four nouns of CrewAI. That's almost
  the entire surface area for this project.
- **WHY the `anthropic/` prefix:** CrewAI routes LLM calls through LiteLLM, which
  uses `provider/model` strings to pick the right backend. Drop the prefix and
  LiteLLM can't tell which provider to call. (Contrast Project 43's Pydantic-AI,
  which uses a colon: `anthropic:claude-opus-5-5`.)

### Defining the agents
```python
researcher = Agent(
    role="Researcher",
    goal=f"Gather accurate, concrete facts about: {topic}",
    backstory="A meticulous analyst who values primary facts over fluff.",
    llm=LLM,
    verbose=True,
)
```
- `role` / `goal` / `backstory` are **not decoration** — CrewAI composes them
  into the agent's system prompt. A sharp backstory measurably changes behaviour,
  so write them like persona instructions, not labels.
- `llm=LLM` pins every agent to the same Claude model. You *could* give each
  agent a different model (cheap model for drudge work, strong model for
  judgement) — Project 38 does exactly that.
- `verbose=True` streams the agent's reasoning and tool activity to the console.
  Invaluable while learning; turn it off in production.

The `writer` and `editor` agents follow the same shape with different personas —
a crisp general-audience explainer, and a ruthless filler-cutting editor.

### Defining the tasks
```python
research_task = Task(
    description=f"Produce 5 key, verifiable facts about: {topic}",
    expected_output="A bullet list of 5 facts.",
    agent=researcher,
)
```
- `description` is the instruction; `expected_output` tells CrewAI (and the
  model) what "done" looks like — it shapes the output format and gives the
  framework a target.
- `agent=researcher` **binds this task to a specific agent.** In the sequential
  process every task names its agent explicitly. (In Project 38's *hierarchical*
  process you omit this and let a manager assign work.)
- The `write_task` and `edit_task` carry no `topic` interpolation — they don't
  need it, because the sequential process feeds them the previous task's output.

### Assembling and running the crew
```python
return Crew(
    agents=[researcher, writer, editor],
    tasks=[research_task, write_task, edit_task],
    process=Process.sequential,   # tasks run in order; outputs chain forward
    verbose=True,
)
```
- **`Process.sequential` is the lesson here.** Tasks execute in list order and
  the output of each is injected into the next task's context. That chaining is
  what turns three isolated prompts into a pipeline.

```python
result = build_crew(topic).kickoff()
```
- `kickoff()` runs the whole crew synchronously and returns the **final task's
  output** — here, the editor's polished summary. (Project 38 passes
  `inputs={...}` to `kickoff()` to fill `{...}` placeholders in task
  descriptions; this project has none, so `kickoff()` takes no arguments.)

### Startup guard
```python
load_dotenv()
if not os.getenv("ANTHROPIC_API_KEY"):
    sys.exit("ERROR: set ANTHROPIC_API_KEY.")
topic = sys.argv[1] if len(sys.argv) > 1 else "why sleep improves memory"
```
- Fails loudly if the key is missing — the same pattern every project in the
  course uses. Note CrewAI needs no explicit client: LiteLLM reads the env var.
- The **topic is a CLI argument**, with a default. Pass your own as the first
  argument.

---

## 3. Running it

```bash
cd project_37_crewai_basics
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

# topic is the first CLI argument (optional — has a default)
python main.py "the benefits of strength training for runners"

# with no argument it falls back to "why sleep improves memory"
python main.py
```

> First `crewai` install pulls a sizeable dependency tree (LiteLLM, pydantic,
> etc.). Expect it to take a minute.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). This shows the *shape* of a real run.
> With `verbose=True`, CrewAI prints a lot of intermediate agent chatter; the
> important part is the chained final result.

```
Running a 3-role CrewAI crew on: 'the benefits of strength training for runners'

# Agent: Researcher
## Task: Produce 5 key, verifiable facts about: the benefits of strength training for runners
## Final Answer:
- Strength training improves running economy (less oxygen at a given pace).
- Heavy, low-rep lifting raises tendon stiffness, aiding force transfer.
- ... (3 more)

# Agent: Writer
## Task: Write a ~150-word summary using the research.
## Final Answer:
Runners who lift get faster not by building bulk but by ... (≈150 words)

# Agent: Editor
## Task: Edit the summary for clarity, concision, and accuracy.
## Final Answer:
Strength training makes runners faster and more durable. ... (tightened)

=== FINAL ===

Strength training makes runners faster and more durable. ... (the editor's polished text)
```

### What to notice
- The **editor's output is what `kickoff()` returns** — the final task wins.
- Each agent's "Final Answer" visibly feeds the next agent: the writer references
  the researcher's bullets, the editor tightens the writer's paragraph. That is
  `Process.sequential` chaining, made visible.
- Compare the *amount of code* here (≈85 lines, mostly declarations) to a
  LangGraph equivalent. CrewAI is terser — but you gave up fine control over
  state and edges to get there.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `litellm.BadRequestError: LLM Provider NOT provided` | model string missing the `anthropic/` prefix | use `"anthropic/claude-opus-5-5"`, not `"claude-opus-5-5"` |
| `AuthenticationError` / 401 from LiteLLM | key not set or wrong | `export ANTHROPIC_API_KEY=...`; confirm with `echo $ANTHROPIC_API_KEY` |
| `ImportError: cannot import name 'Agent' from 'crewai'` | very old / mismatched `crewai` | `pip install -U "crewai>=0.80.0"` |
| Output ignores the chaining (writer re-researches) | `Process` not set, or tasks reordered | keep `process=Process.sequential` and tasks in pipeline order |
| Runs forever / huge token bill | `verbose=True` plus a vague task loops | tighten `expected_output`; it bounds what "done" means |
| `NotImplementedError`/model not found via LiteLLM | model id typo | the id is `claude-opus-5-5` (no date suffix), prefixed `anthropic/` |

---

## 6. Experiments (make it yours)

1. **Add a fourth role.** Insert a `fact_checker` agent and a task between writer
   and editor. Watch the sequential chain lengthen and the context grow.
2. **Mixed models.** Give the `researcher` `"anthropic/claude-haiku-5-5"` (cheap,
   fast) and keep the editor on `claude-opus-5-5`. Confirm quality holds while
   cost drops — this is the pattern Project 38 formalizes.
3. **Break the chain deliberately.** Switch `expected_output` on the write task to
   something vague ("some text") and observe how a weak target degrades the whole
   downstream pipeline. The lesson: `expected_output` is load-bearing.

## 7. Mastered when…
A 3-role crew produces a finished artifact and you can articulate CrewAI's
**role/goal/backstory + Task + sequential Process** model *against* LangGraph's
**explicit state/nodes/edges** — what each buys and costs. Next: **Project 38**
replaces the fixed sequential order with a `Process.hierarchical` manager that
*decides* who works, and adds a custom `@tool` — CrewAI's answer to the
supervisor pattern.
