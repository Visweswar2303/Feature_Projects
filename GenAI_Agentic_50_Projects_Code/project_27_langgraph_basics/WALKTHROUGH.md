# Project 27 — LangGraph fundamentals · Deep Walkthrough

> A deterministic 3-node graph (intake → process → format) with typed shared
> state and a reducer field. This is the machinery — `StateGraph`, `TypedDict`,
> nodes, edges, reducers — that every multi-agent project in Tier 4 builds on.

---

## 1. The mental model

A LangGraph app is a **state machine**. There is one shared `State` object (a
`TypedDict`). Each **node** is a function `State -> partial update`; the engine
**merges** that partial dict back into the shared state and moves along the
**edges** to the next node. You never mutate state in place and you never return
the whole thing — you return *only the fields you changed*.

The subtle part is **how** two updates to the same field combine. By default a
field is **overwritten** (last write wins). If you annotate it with a
**reducer** (`Annotated[list[str], operator.add]`), updates are *combined* with
that function instead — for `operator.add` on a list, that means **append**.

This project is deliberately linear (no branching yet) so the only new idea is
state plumbing:

```
 START
   │
   ▼
┌────────┐   {"cleaned": ..., "log":[...]}   ┌─────────┐   {"result":..., "log":[...]}   ┌────────┐
│ intake │ ───────────────────────────────▶ │ process │ ──────────────────────────────▶ │ format │ ──▶ END
└────────┘                                   └─────────┘                                  └────────┘
   normalizes text                           calls Claude to                             wraps result as
   → cleaned                                  summarize → result                          "SUMMARY: ..."

 State (TypedDict), shared by all nodes:
   raw      : str              (input, set once)
   cleaned  : str              (overwrite field)
   result   : str              (overwrite field)
   log      : list[str]  ◀── Annotated[..., operator.add]  → APPENDS each node's entry
```

Watch the `log` field: three nodes each return a one-element list, and the
reducer concatenates them into a three-entry history. That is the whole lesson.

---

## 2. Code walkthrough (block by block)

### Imports & config
```python
import operator
import os, sys
from typing import Annotated, TypedDict

import anthropic
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph

MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()
```
- `StateGraph` is the graph builder; `START` and `END` are the two sentinel
  nodes every graph has (the virtual entry and exit).
- `operator.add` is the reducer we attach to a list field — nothing LangGraph-
  specific, just the `+` function.
- `Annotated` lets us tag a type with metadata (the reducer) that LangGraph
  reads at compile time.

### The state schema — the heart of the project
```python
class State(TypedDict):
    raw: str
    cleaned: str
    result: str
    # Annotated[..., operator.add] makes `log` a REDUCER field: node updates are
    # concatenated (list + list) instead of replacing the previous value.
    log: Annotated[list[str], operator.add]
```
- `State` is the single shared schema. Every node receives the whole `State` and
  returns a **partial** dict of just the keys it writes.
- `raw`, `cleaned`, `result` are **plain** fields → **overwrite** semantics. If
  two nodes write `result`, the later one wins (this is why `format` can replace
  `process`'s value — see below).
- `log` is a **reducer** field. When a node returns `{"log": ["x"]}`, LangGraph
  computes `old_log + ["x"]`, so the list grows instead of being clobbered.

### Node 1 — intake (pure Python, no model)
```python
def intake(state: State) -> dict:
    cleaned = " ".join(state["raw"].split()).strip()
    return {"cleaned": cleaned, "log": ["intake: normalized whitespace"]}
```
- Reads `raw`, collapses runs of whitespace, writes `cleaned`.
- Returns a partial dict: it touches only `cleaned` and `log`. It does **not**
  return `raw` or `result` — those are left untouched.

### Node 2 — process (the model call)
```python
def process(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=200,
        system="Summarize the user's text in one sentence.",
        messages=[{"role": "user", "content": state["cleaned"]}],
    )
    summary = "".join(b.text for b in resp.content if b.type == "text")
    return {"result": summary, "log": ["process: summarized"]}
```
- The only node that hits the API. It summarizes `cleaned` and writes the raw
  summary into `result`.
- Same block-iteration pattern as every project: `response.content` is a list of
  content blocks; filter `type == "text"` and join.

### Node 3 — format (transform the result)
```python
def format_node(state: State) -> dict:
    formatted = f"SUMMARY: {state['result']}"
    return {"result": formatted, "log": ["format: wrapped output"]}
```
- **Overwrite semantics in action.** `format` writes `result` *again*. Because
  `result` has no reducer, this **replaces** the value `process` wrote — exactly
  what we want (we wrap, we don't append to the summary).
- Meanwhile its `log` entry is *appended*, because `log` does have a reducer.
  Same mechanism, opposite behaviour — that contrast is the point of the project.

### Building & compiling the graph
```python
def build_graph():
    g = StateGraph(State)
    g.add_node("intake", intake)
    g.add_node("process", process)
    g.add_node("format", format_node)
    g.add_edge(START, "intake")
    g.add_edge("intake", "process")
    g.add_edge("process", "format")
    g.add_edge("format", END)
    return g.compile()
```
- `add_node(name, fn)` registers a node. The name is how edges refer to it.
- `add_edge(a, b)` is an **unconditional** edge: after `a` finishes, always go to
  `b`. Here the edges form one straight line `START → intake → process → format → END`.
- `compile()` validates the graph (all edges point at real nodes, there's a path
  from START to END) and returns a runnable object.

### The driver loop
```python
out = graph.invoke({"raw": text, "log": []})
print(f"\n{out['result']}")
print("   state.log (reducer appended each node's entry):")
for line in out["log"]:
    print(f"     - {line}")
```
- `invoke(initial_state)` runs the whole graph and returns the **final** merged
  state. Note the initial state seeds `log` with `[]` so the reducer has a list
  to append onto.
- `out["result"]` is the formatted summary; `out["log"]` is the full 3-entry
  history the reducer assembled.

---

## 3. Running it

```bash
cd project_27_langgraph_basics
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run (wording varies; the model summary differs
> every time). This shows the *shape* and the node ordering.

```
LangGraph fundamentals. Enter text to run through the graph, or 'quit'.

text > The   quarterly    report showed   revenue up twelve percent, though costs also rose.

SUMMARY: Quarterly revenue rose 12% but costs increased as well.
   state.log (reducer appended each node's entry):
     - intake: normalized whitespace
     - process: summarized
     - format: wrapped output

text > quit
```

### What to notice
- The three `log` lines appear **in node order** — proof the reducer *appended*
  each node's contribution rather than overwriting.
- `result` shows only the final `SUMMARY: ...` value, **not** the raw summary
  from `process`. That field was overwritten because it has no reducer.
- Your messy input (double spaces) came out normalized — that was `intake`,
  before the model ever saw it.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Only the last `log` entry appears (`["format: wrapped output"]`) | Removed the `Annotated[..., operator.add]` reducer — `log` became an overwrite field | Restore the reducer annotation on `log` |
| `KeyError: 'log'` inside a node / reducer crash | Didn't seed `log` in the initial state | Pass `{"raw": text, "log": []}` to `invoke` |
| `ValueError: Node 'process' is a dead-end` or "no path to END" at compile | Missing an edge, or an edge points at a misspelled node name | Ensure every node is wired and names match `add_node` exactly |
| `result` holds the raw summary, not `SUMMARY: ...` | `format` node not reached, or edge order wrong | Check `process → format → END` edges exist |
| Node returns the whole `State` and later fields vanish | Returned full state instead of a partial dict (overwrote reducer fields with stale values) | Return only the keys the node changed |
| `AuthenticationError` / empty summary | `ANTHROPIC_API_KEY` unset | export the key or use a `.env` |

---

## 6. Experiments (make it yours)

1. **Kill the reducer.** Delete `Annotated[..., operator.add]` on `log` (make it
   plain `list[str]`) and re-run — the log collapses to a single entry. That one
   edit *is* the reducer lesson.
2. **Add a `word_count` reducer field** typed `Annotated[int, operator.add]` and
   have each node return its own word count; watch the integers sum across nodes.
3. **Insert a 4th node** `classify` between `process` and `format` that labels
   the summary (e.g. "finance"/"other") into a new state field — practice adding
   a node + rewiring two edges.

## 7. Mastered when…
You can explain, from memory, why nodes return *partial* updates, when a field is
overwritten vs. appended, and what a reducer is. Next: **Project 28** turns the
straight line into a real control-flow graph — `add_conditional_edges` to
**branch** on state and form a **cycle** (a retry loop).
