# Project 38 — CrewAI hierarchical process + custom tools · Deep Walkthrough

> A **manager** agent (CrewAI auto-creates it) delegates work dynamically to a
> planner and a local expert, and one agent carries a custom `@tool`. CrewAI's
> answer to the supervisor pattern — the manager decides who does what, not you.

---

## 1. The mental model

Project 37 used `Process.sequential`: *you* fixed the order (research → write →
edit). That's fine when the pipeline is known in advance. But many problems
aren't linear — you want a coordinator that looks at the task and *decides* which
specialist to use, in what order, how many times.

`Process.hierarchical` is that coordinator. When you set it, **CrewAI
automatically creates a manager agent** powered by `manager_llm`. The manager:
- reads the task,
- decides which worker agent should act,
- delegates to it (passing context),
- inspects the result, and loops until the task is satisfied.

You define the **workers**; CrewAI builds the **boss**. Crucially, worker tasks
carry **no `agent=` binding** — assignment is the manager's job, not yours.

```
                      ┌──────────────────────────┐
         request ───▶ │   MANAGER (manager_llm)   │  ← auto-created by CrewAI
                      │   claude-opus-5-5         │
                      └────────┬─────────┬────────┘
                   delegates   │         │   delegates
                      ┌────────▼───┐ ┌───▼──────────┐
                      │  Planner   │ │ Local Expert │   workers (claude-haiku-5-5)
                      │ +tool:     │ │              │
                      │ distance_… │ │              │
                      └────────────┘ └──────────────┘
                              │
                     calls ───▼───  distance_estimator(city_a, city_b) -> str
```

This is the same role a **LangGraph supervisor** played in Project 29 — except
there you wrote the routing logic by hand (a node that returns the next node's
name). Here CrewAI *generates* the supervisor from a single `manager_llm`
argument. Less control, far less code.

Note the **model split**: the manager (judgement-heavy delegation) runs on
`claude-opus-5-5`; the workers (bounded execution) run on the cheaper, faster
`claude-haiku-5-5`. That is deliberate cost engineering.

---

## 2. Code walkthrough (block by block)

### Two models, two tiers
```python
from crewai.tools import tool

MANAGER_LLM = "anthropic/claude-opus-5-5"
WORKER_LLM = "anthropic/claude-haiku-5-5"
```
- `claude-opus-5-5` is the default, most capable model — the right choice for the
  manager, whose job is reasoning about *who does what*.
- `claude-haiku-5-5` is the cheap/fast model — fine for the bounded worker tasks.
- **WHY split:** in a hierarchical crew the manager is called repeatedly to make
  routing decisions. Spending Opus tokens on the deciding layer and Haiku tokens
  on the doing layer is the standard cost-vs-quality tradeoff.
- Both keep the LiteLLM `anthropic/` provider prefix.

### A custom CrewAI tool
```python
@tool("distance_estimator")
def distance_estimator(city_a: str, city_b: str) -> str:
    """Roughly estimate travel feasibility between two place names (demo stub)."""
    return (f"Estimated travel between {city_a} and {city_b}: walkable if same "
            "district, else ~15-30 min by metro.")
```
- The **`@tool("name")` decorator** (from `crewai.tools`) turns a plain Python
  function into something an agent can call. CrewAI derives the tool's schema
  from the signature and the **docstring becomes the tool description** the model
  reads to decide when to call it — so that docstring is a prompt, not a comment.
- This one is a stub returning canned text. A real tool would hit a maps API; the
  point is the **interface**: typed args in, string out.

### Workers (one holds the tool)
```python
planner = Agent(
    role="Trip Planner",
    goal="Design a realistic, enjoyable itinerary",
    backstory="A seasoned travel planner who sequences activities sensibly.",
    llm=WORKER_LLM,
    tools=[distance_estimator],   # ← only the planner gets the tool
    verbose=True,
)
local = Agent(
    role="Local Expert",
    goal="Add authentic local recommendations and practical tips",
    backstory="A long-time resident who knows the non-touristy spots.",
    llm=WORKER_LLM,
    verbose=True,
)
```
- `tools=[distance_estimator]` attaches the tool to **one** agent. Tools are
  per-agent capabilities — the local expert can't call it. Give tools only to the
  agents that should have them (least privilege, same instinct as Project 42's
  allow-list).
- Both workers run on `WORKER_LLM`.

### A task with no agent — and a placeholder
```python
task = Task(
    description="Produce a day-by-day itinerary with timing and local tips. {input}",
    expected_output="A clear day-by-day plan with practical notes.",
)
```
- **No `agent=` argument.** This is the hierarchical difference: the task is
  *unassigned*, and the manager decides which worker (or workers) handle it.
- `{input}` is a **template placeholder** filled at `kickoff` time.

### The hierarchical crew
```python
return Crew(
    agents=[planner, local],
    tasks=[task],
    process=Process.hierarchical,
    manager_llm=MANAGER_LLM,
    verbose=True,
)
```
- `process=Process.hierarchical` switches on the auto-manager.
- **`manager_llm=MANAGER_LLM` is mandatory for hierarchical** — it's the model
  that *becomes* the delegating manager. Omit it and CrewAI has no boss to run.
- `agents=[planner, local]` lists only the workers; the manager is not in this
  list — CrewAI adds it.

### Running with inputs
```python
result = build_crew().kickoff(inputs={"input": prompt})
```
- **`inputs={"input": prompt}` fills the `{input}` placeholder** in the task
  description. This is how a templated crew receives per-run data — contrast
  Project 37, whose `kickoff()` took no arguments because its tasks had no
  placeholders.

### Startup guard
```python
load_dotenv()
if not os.getenv("ANTHROPIC_API_KEY"):
    sys.exit("ERROR: set ANTHROPIC_API_KEY.")
prompt = sys.argv[1] if len(sys.argv) > 1 else "plan a 2-day Rome food tour"
```
- Same loud-fail guard. The request is the first CLI argument, with a default.

---

## 3. Running it

```bash
cd project_38_crewai_hierarchical
pip install -r requirements.txt      # note: also installs crewai-tools

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

# request is the first CLI argument (optional — has a default)
python main.py "plan a simple 3-day Lisbon itinerary"

# with no argument it falls back to "plan a 2-day Rome food tour"
python main.py
```

> `requirements.txt` here adds `crewai-tools` on top of `crewai`. The `@tool`
> decorator itself comes from `crewai.tools` (shipped with `crewai`), but the
> tools package is pinned for the broader tool ecosystem.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). Illustrative shape only. The manager's
> delegation chatter is the thing to watch.

```
Hierarchical CrewAI (manager delegates). Request: 'plan a simple 3-day Lisbon itinerary'

# Agent: Crew Manager
## Task: Produce a day-by-day itinerary ... plan a simple 3-day Lisbon itinerary
   → Delegating to: Trip Planner
      "Draft a 3-day structure with timing."

# Agent: Trip Planner
   Using tool: distance_estimator("Alfama", "Belém")
   Observation: Estimated travel between Alfama and Belém: ... ~15-30 min by metro.
## Partial: Day 1 Alfama morning, Belém afternoon ...

# Agent: Crew Manager
   → Delegating to: Local Expert
      "Add authentic, non-touristy recommendations."

# Agent: Local Expert
## Partial: Skip the Time Out Market lunch rush; try ...

# Agent: Crew Manager
## Final Answer:
Day 1 — Alfama & Belém: ...
Day 2 — ...
Day 3 — ...

=== FINAL ===

Day 1 — Alfama & Belém: ... (the manager's synthesized plan)
```

### What to notice
- **You never told the manager to call the planner first.** It chose the order.
  That is the hierarchical process doing the routing you wrote by hand in the
  LangGraph supervisor (Project 29).
- The `distance_estimator` tool call appears inside the **planner's** turn only —
  tools are per-agent.
- The manager synthesizes the workers' partials into one final answer; that
  synthesis is what `kickoff()` returns.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `manager_llm is required for hierarchical process` | hierarchical set without a manager model | pass `manager_llm="anthropic/claude-opus-5-5"` |
| `{input}` appears literally in output | forgot `inputs={"input": ...}` on `kickoff` | call `kickoff(inputs={"input": prompt})` to fill the placeholder |
| `ModuleNotFoundError: crewai.tools` | `crewai` too old / partial install | `pip install -U crewai crewai-tools` |
| Tool never gets called | docstring too vague, or tool on the wrong agent | sharpen the docstring (it's the model's trigger); confirm `tools=[...]` is on the right agent |
| `litellm ... LLM Provider NOT provided` | missing `anthropic/` prefix on a model string | prefix **both** `MANAGER_LLM` and `WORKER_LLM` |
| Manager loops / high token cost | open-ended task, Opus manager called many times | tighten `expected_output`; keep workers on the Haiku model |

---

## 6. Experiments (make it yours)

1. **Add a real tool.** Replace the `distance_estimator` stub with a call to a
   free geocoding/maps API. Keep the signature and docstring stable so the
   manager's behaviour doesn't change — only the observation does.
2. **Flip the manager model.** Set `MANAGER_LLM` to `claude-haiku-5-5` and watch
   delegation quality degrade (worse worker selection, more loops). This shows
   *why* the deciding layer earns the stronger model.
3. **Add a third worker + a competing goal.** Introduce a "Budget Checker" whose
   goal conflicts with the planner's, and observe how the manager mediates. This
   is where hierarchical earns its keep over sequential.

## 7. Mastered when…
You can state **when CrewAI hierarchical suffices and when you'd reach for
LangGraph**: hierarchical when auto-delegation over a small roster is "good
enough" and you want minimal code; LangGraph when you need explicit control over
state, branching, retries, and exactly who runs when. Next: **Project 39** leaves
CrewAI for **AutoGen**, where the orchestration primitive isn't roles and tasks
but a *conversation* between agents.
