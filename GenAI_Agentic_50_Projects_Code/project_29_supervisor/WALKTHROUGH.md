# Project 29 — Supervisor pattern · Deep Walkthrough

> A **supervisor agent** decides which worker (researcher / writer / reviewer)
> handles each step and when the task is done. Workers write into shared state,
> report back to the supervisor, and the loop continues until the supervisor
> says `FINISH`. This is the backbone topology of most production multi-agent
> systems.

---

## 1. The mental model

Project 28's router was a plain `if/else`. Here the router is itself an **LLM
call**: a supervisor reads the work done so far and *decides*, in structured
JSON, which worker to run next and what to tell it — or to finish.

The shape is a **hub-and-spoke cycle**: every worker edges *back* to the
supervisor, so control always returns to the hub for the next decision. This is
Project 28's conditional-edge + cycle machinery, scaled to N workers.

```
                     START
                       │
                       ▼
               ┌───────────────┐   supervisor = LLM router
        ┌─────▶│  supervisor   │   returns {next, instruction} as JSON
        │      └───────────────┘
        │              │ route(state)  reads latest __DECISION__ (or step budget)
        │   ┌──────────┼───────────┬──────────────┐
        │   ▼          ▼           ▼              ▼
        │ researcher  writer    reviewer       finish ──▶ END
        │   │          │           │
        └───┴──────────┴───────────┘   every worker edges BACK to supervisor
            (worker output appended to scratch, then supervisor decides again)

 Guard: route() forces "finish" once steps >= MAX_STEPS (6), so the hub can't
 ping-pong forever.
```

Two design tricks worth flagging before the code:
- The supervisor doesn't call workers directly; it **stashes its decision into
  shared state** (a `__DECISION__` marker in `scratch`). The router and the
  worker nodes then *read* that marker. State is the only channel.
- `scratch` is a **reducer list** so every worker's output *accumulates* instead
  of overwriting — the supervisor needs the full history to decide.

---

## 2. Code walkthrough (block by block)

### Config, worker roster, decision schema
```python
MODEL = "claude-opus-5-5"
WORKER_MODEL = "claude-haiku-5-5"   # cheaper for worker steps
MAX_STEPS = 6
WORKERS = ["researcher", "writer", "reviewer"]

class Decision(BaseModel):
    next: str          # one of WORKERS or 'FINISH'
    instruction: str   # what the chosen worker should do
```
- **Model tiering**: the supervisor (the hard decision) uses the strong
  `claude-opus-5-5`; the workers use cheap/fast `claude-haiku-5-5`. You pay for
  intelligence only where it matters.
- `Decision` forces the supervisor's reply into `{next, instruction}` — a worker
  name (or `FINISH`) plus a one-line task.

### State with a reducer
```python
class State(TypedDict):
    task: str
    scratch: Annotated[list[str], operator.add]   # worker outputs accumulate here
    steps: int
    final: str
```
- `scratch` holds **both** the supervisor's `__DECISION__` markers and the
  workers' outputs, all appended (reducer). It's the shared blackboard.

### The supervisor node — an LLM as router
```python
def supervisor(state: State) -> dict:
    done_work = "\n".join(state["scratch"]) or "(nothing yet)"
    resp = client.messages.create(
        model=MODEL, max_tokens=250,
        system=(f"You are a supervisor coordinating workers {WORKERS}. "
                "Decide the NEXT worker and give a one-line instruction, or choose "
                "'FINISH' when the task is complete. Don't repeat finished work. "
                "JSON: next, instruction."),
        messages=[{"role": "user",
                   "content": f"TASK: {state['task']}\n\nWORK SO FAR:\n{done_work}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Decision.model_json_schema()}},
    )
    d = Decision.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text"))
    print(f"   [supervisor] -> {d.next}: {d.instruction}")
    # Stash the decision in scratch so the worker node can read the instruction.
    return {"scratch": [f"__DECISION__ {d.next} :: {d.instruction}"],
            "steps": state.get("steps", 0) + 1}
```
- It sees the whole `scratch` history and is told *not to repeat finished work* —
  that's what pushes it through researcher → writer → reviewer → FINISH rather
  than looping on one worker.
- Its decision is written to `scratch` as a `__DECISION__ <next> :: <instruction>`
  line. It does **not** invoke a worker — it just records intent and bumps `steps`.

### Reading the latest instruction
```python
def _latest_instruction(state: State) -> str:
    for line in reversed(state["scratch"]):
        if line.startswith("__DECISION__"):
            return line.split("::", 1)[1].strip()
    return state["task"]
```
- Scans `scratch` **backwards** for the most recent decision and extracts the
  instruction after `::`. The marker convention is how the worker nodes find out
  what the supervisor asked for.

### Workers built by a factory
```python
def make_worker(role: str):
    def worker(state: State) -> dict:
        instruction = _latest_instruction(state)
        resp = client.messages.create(
            model=WORKER_MODEL, max_tokens=500,
            system=f"You are the {role}. Do exactly the instruction, concisely.",
            messages=[{"role": "user",
                       "content": f"TASK CONTEXT: {state['task']}\nINSTRUCTION: {instruction}"}],
        )
        out = "".join(b.text for b in resp.content if b.type == "text")
        print(f"   [{role}] done")
        return {"scratch": [f"{role}: {out}"]}
    return worker
```
- A **closure factory**: `make_worker("researcher")` returns a node function
  specialized to that role, so all three workers share one implementation.
- Each worker appends `"{role}: {output}"` to `scratch` (reducer → history grows).

### Finish node — the deliverable
```python
def finish(state: State) -> dict:
    body = "\n".join(l for l in state["scratch"] if not l.startswith("__DECISION__"))
    resp = client.messages.create(
        model=MODEL, max_tokens=600,
        system="Produce the final deliverable from the collected work.",
        messages=[{"role": "user", "content": f"TASK: {state['task']}\n\nWORK:\n{body}"}],
    )
    return {"final": "".join(b.text for b in resp.content if b.type == "text")}
```
- Strips the internal `__DECISION__` bookkeeping lines and synthesizes the real
  worker outputs into one final answer (back on the strong model).

### The router — decision + step guard
```python
def route(state: State) -> str:
    if state["steps"] >= MAX_STEPS:
        return "finish"
    for line in reversed(state["scratch"]):
        if line.startswith("__DECISION__"):
            nxt = line.split("::", 1)[0].replace("__DECISION__", "").strip()
            return "finish" if nxt == "FINISH" else nxt
    return "finish"
```
- Guard first: `steps >= MAX_STEPS` forces `finish` no matter what — the anti-
  ping-pong budget.
- Otherwise it parses the `next` field out of the latest `__DECISION__` and
  returns the worker name (or `finish` when the supervisor said `FINISH`).

### Wiring the hub-and-spoke
```python
def build_graph():
    g = StateGraph(State)
    g.add_node("supervisor", supervisor)
    for role in WORKERS:
        g.add_node(role, make_worker(role))
    g.add_node("finish", finish)
    g.add_edge(START, "supervisor")
    routes = {r: r for r in WORKERS} | {"finish": "finish"}
    g.add_conditional_edges("supervisor", route, routes)
    for role in WORKERS:
        g.add_edge(role, "supervisor")   # workers report back to supervisor
    g.add_edge("finish", END)
    return g.compile()
```
- `routes` maps each worker name to itself plus `"finish" → "finish"` — the full
  set of targets the supervisor can pick.
- The loop closes with `add_edge(role, "supervisor")` for every worker: each
  spoke returns to the hub. Only `finish → END` leaves the cycle.

### Driver
```python
out = graph.invoke({"task": task, "scratch": [], "steps": 0})
print(f"\nFINAL >\n{out['final']}\n")
```

---

## 3. Running it

```bash
cd project_29_supervisor
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. The supervisor's exact delegation order
> and the final text vary; the *trace shape* is what's stable.

```
Supervisor multi-agent (researcher / writer / reviewer).
Try: 'Write a short blog intro about why unit tests matter.'

task > Write a short blog intro about why unit tests matter.
   [supervisor] -> researcher: Gather 3 concrete reasons unit tests help teams.
   [researcher] done
   [supervisor] -> writer: Draft a 4-sentence blog intro using those reasons.
   [writer] done
   [supervisor] -> reviewer: Tighten wording and check the hook lands.
   [reviewer] done
   [supervisor] -> FINISH: The intro is complete and polished.

FINAL >
Every engineer has shipped a "tiny, safe" change that quietly broke something
three modules away. Unit tests are the cheapest insurance against exactly that...

task > quit
bye
```

### What to notice
- The trace alternates **`[supervisor] -> X`** then **`[X] done`** — the hub
  decides, the spoke works, control returns to the hub. That rhythm *is* the
  supervisor pattern.
- The last supervisor line is `-> FINISH`, which the router maps to the `finish`
  node → `END`. A clean, self-decided termination.
- If the supervisor never said FINISH, you'd see the loop stop at exactly
  `MAX_STEPS` (6) supervisor turns — the budget guard.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `InvalidUpdateError` / unknown node at compile | Supervisor's `next` (hence `route`'s return) isn't in `routes` | Keep `routes = {r:r for r in WORKERS} | {"finish":"finish"}`; validate `next` against `WORKERS` |
| Loops forever / `GraphRecursionError` | Supervisor never chooses FINISH and `MAX_STEPS` guard removed | Keep the `steps >= MAX_STEPS` check at the top of `route` |
| Supervisor repeats the same worker endlessly | It isn't seeing prior work | Keep `scratch` as a **reducer** and feed `done_work` into the prompt |
| Worker does the wrong thing | `_latest_instruction` not finding the marker (format changed) | Preserve the `__DECISION__ next :: instruction` marker format |
| `__DECISION__` lines leak into the final report | `finish` not filtering them | Keep the `if not l.startswith("__DECISION__")` filter |
| `ValidationError` on the supervisor reply | Non-JSON decision | Keep `output_config` json_schema on the supervisor call |

---

## 6. Experiments (make it yours)

1. **Add a `coder` worker.** Append `"coder"` to `WORKERS` — the factory, routes
   map, and back-edges all pick it up automatically. Give a coding task and watch
   the supervisor route to it. (This is the payoff of the roster-driven wiring.)
2. **Shrink the budget.** Set `MAX_STEPS = 2` and give a task needing all three
   workers — watch the guard cut it off before FINISH, and read the (incomplete)
   deliverable.
3. **Expose the reasoning.** Add a `rationale` field to `Decision` and print it in
   the supervisor trace line to see *why* it picked each worker.

## 7. Mastered when…
A task flows across workers under supervisor control and terminates cleanly, and
you can explain how state (the `scratch` blackboard) is the only channel between
the hub and its spokes. Next: **Project 30** makes any graph **durable** — a
SQLite checkpointer that lets a run pause, persist, and resume by `thread_id`.
