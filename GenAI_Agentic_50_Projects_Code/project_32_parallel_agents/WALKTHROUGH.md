# Project 32 — Parallel agents + map-reduce · Deep Walkthrough

> Fan out one worker **per document**, summarize them all **concurrently**, then
> fan back in to synthesize one overview. The new machinery is LangGraph's
> **`Send` API** (dynamic parallel dispatch) and a **reducer** on the collecting
> field so concurrent writes don't clobber each other.

---

## 1. The mental model

Everything so far ran nodes **one at a time**. Map-reduce needs many copies of a
worker running **at once**, each on a different slice of the input, then a single
merge step.

LangGraph expresses this with the **`Send` API**. A conditional edge's function
can return a *list of `Send(node_name, payload)` objects* instead of a routing
string. LangGraph then spawns **one invocation of that node per `Send`**, each
with its own private payload, and runs them in parallel. All of them write into
the same shared field — which is exactly why that field **must have a reducer**:
without `operator.add`, the parallel writes race and overwrite each other.

```
                       START
                         │
                 fan_out(state)  ── returns [ Send("summarize", {doc: d}) for each doc ]
         ┌───────────────┼───────────────┬───────────────┐
         ▼               ▼               ▼               ▼
   summarize(doc0)  summarize(doc1)  summarize(doc2)  summarize(doc3)   ◀── run in PARALLEL
         │               │               │               │
         └──── each returns {"summaries": [one_summary]} ────┘
                         │   reducer: operator.add  → list CONCATENATES safely
                         ▼
                   ┌────────────┐
                   │ synthesize │  reads all summaries → one executive overview
                   └────────────┘
                         │
                         ▼
                        END

 "map"  = the parallel summarize workers (fan-out)
 "reduce" = synthesize merging their outputs (fan-in)
```

Model tiering appears again: cheap `claude-haiku-5-5` for the many per-doc
summaries, strong `claude-opus-5-5` for the single synthesis.

---

## 2. Code walkthrough (block by block)

### Imports, models, and the input docs
```python
from langgraph.constants import Send
from langgraph.graph import END, START, StateGraph

MODEL = "claude-haiku-5-5"       # cheap/fast per-doc summaries
SYNTH_MODEL = "claude-opus-5-5"  # stronger synthesis

DOCS = [
    "Quarterly sales rose 12% in EMEA, driven by the new SaaS tier.",
    "APAC saw flat growth; supply delays hurt hardware shipments.",
    "The Americas grew 8%; churn dropped after the loyalty program launch.",
    "R&D spend increased 20% focused on the AI assistant feature.",
]
```
- `Send` is imported from `langgraph.constants` — it's the object that carries
  *(target node, payload)* for dynamic dispatch.
- Four docs → four parallel workers.

### Two states — overall vs. worker
```python
class OverallState(TypedDict):
    docs: list[str]
    # Reducer: parallel workers each append their summary. Without operator.add
    # here, concurrent writes would clobber each other.
    summaries: Annotated[list[str], operator.add]
    overview: str

class WorkerState(TypedDict):
    doc: str
```
- `OverallState` is the graph's shared state. `summaries` is the **reduce target**
  and carries the `operator.add` reducer — this is the single most important line
  in the project. Four workers finish at (roughly) the same time and each returns
  `{"summaries": [s]}`; the reducer concatenates them into a 4-element list.
- `WorkerState` is the *private* shape each parallel `summarize` invocation
  receives — just its one `doc`. The `Send` payload must match this shape.

### fan_out — the dispatcher
```python
def fan_out(state: OverallState):
    """Return a list of Send() objects — one worker invocation per document."""
    print(f"   [fan-out] dispatching {len(state['docs'])} parallel workers")
    return [Send("summarize", {"doc": d}) for d in state["docs"]]
```
- This is the map step. It returns a **list of `Send`** objects — one
  `Send("summarize", {"doc": d})` per document. LangGraph reads that list and
  launches that many `summarize` nodes concurrently, each with its own `{"doc":..}`.
- It does no work itself; it only *schedules* the fan-out.

### summarize — the parallel worker
```python
def summarize(state: WorkerState) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=120,
        system="Summarize the text in one short sentence.",
        messages=[{"role": "user", "content": state["doc"]}],
    )
    s = "".join(b.text for b in resp.content if b.type == "text").strip()
    return {"summaries": [s]}
```
- Receives `WorkerState` (just `doc`), summarizes it, returns a **one-element
  list** `{"summaries": [s]}`. Each worker contributes one element; the reducer
  on the overall state does the merging. A worker never sees the others' output.

### synthesize — the reduce step
```python
def synthesize(state: OverallState) -> dict:
    joined = "\n".join(f"- {s}" for s in state["summaries"])
    resp = client.messages.create(
        model=SYNTH_MODEL, max_tokens=400,
        system="Synthesize these points into a 3-sentence executive overview.",
        messages=[{"role": "user", "content": joined}],
    )
    return {"overview": "".join(b.text for b in resp.content if b.type == "text")}
```
- Runs **once**, after all workers have finished and the reducer has assembled
  the full `summaries` list. Produces the single merged overview on the strong
  model. This is the fan-in.

### Wiring fan-out and fan-in
```python
def build_graph():
    g = StateGraph(OverallState)
    g.add_node("summarize", summarize)
    g.add_node("synthesize", synthesize)
    # Conditional edge from START whose function returns Send() objects => fan-out.
    g.add_conditional_edges(START, fan_out, ["summarize"])
    g.add_edge("summarize", "synthesize")   # fan-in: all workers feed synthesize
    g.add_edge("synthesize", END)
    return g.compile()
```
- `add_conditional_edges(START, fan_out, ["summarize"])` — the conditional edge's
  function (`fan_out`) returns `Send`s instead of a route key, which is how
  LangGraph knows to parallel-dispatch. The third arg lists the possible targets.
- `add_edge("summarize", "synthesize")` — a plain edge from the (many) workers to
  the single synthesize node. LangGraph waits for **all** parallel `summarize`
  invocations to complete before `synthesize` runs. That barrier is the fan-in.

### Driver (single run, no REPL)
```python
out = graph.invoke({"docs": DOCS, "summaries": []})
print("Per-doc summaries:")
for s in out["summaries"]:
    print(f"   - {s}")
print(f"\nOVERVIEW:\n{out['overview']}\n")
```
- Seeds `summaries=[]` so the reducer has a list to append onto.

---

## 3. Running it

```bash
cd project_32_parallel_agents
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

Note: this project runs once over the built-in `DOCS` and exits — there's no
input prompt.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Summary wording varies; the structure
> (one line per doc, then one overview) is fixed.

```
Map-reduce: summarize docs in parallel, then synthesize.

   [fan-out] dispatching 4 parallel workers
Per-doc summaries:
   - EMEA sales grew 12%, led by the new SaaS tier.
   - APAC growth was flat as supply delays hit hardware.
   - The Americas grew 8% with lower churn after a loyalty program.
   - R&D spend rose 20%, concentrated on the AI assistant.

OVERVIEW:
Global performance was uneven: EMEA and the Americas grew on SaaS and loyalty
gains while APAC stalled on supply issues. The 20% R&D increase signals a bet on
the AI assistant. Prioritize fixing the APAC supply chain to unlock flat markets.
```

### What to notice
- `[fan-out] dispatching 4 parallel workers` prints **once**, then four summaries
  appear — the four `summarize` invocations all ran and the reducer collected
  their outputs into one list.
- All four summaries are present and distinct — the reducer prevented them from
  overwriting one another. Remove `operator.add` and you'd get **only one**
  (whichever wrote last).
- `OVERVIEW` is a single synthesis over all four — the fan-in barrier worked.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Only one summary survives in `summaries` | Dropped the `operator.add` reducer — parallel writes clobber | Keep `summaries: Annotated[list[str], operator.add]` |
| `InvalidUpdateError: can receive only one value per step` | Parallel nodes write a **non-reducer** field | Add a reducer to any field multiple parallel workers write |
| `KeyError: 'doc'` in `summarize` | `Send` payload shape doesn't match `WorkerState` | Send `{"doc": d}`; keep `WorkerState` in sync |
| Nothing fans out / runs sequentially | `fan_out` returned strings, not `Send` objects | Return `[Send("summarize", {...}) for ...]` |
| `synthesize` runs before all summaries are in | Expecting it per-worker | It's correct — the `summarize → synthesize` edge is a barrier; it runs once after all workers |
| Reducer crash on first run | `summaries` not seeded | Pass `{"docs": DOCS, "summaries": []}` to `invoke` |

---

## 6. Experiments (make it yours)

1. **Break the reducer.** Change `summaries` to plain `list[str]` and re-run —
   you'll hit `InvalidUpdateError` (or lose all but one summary). That failure is
   the clearest proof of *why* reducers exist for parallel fan-in.
2. **Scale the fan-out.** Add 6 more docs to `DOCS` and watch `[fan-out]
   dispatching 10 parallel workers` — the graph structure doesn't change, only
   the data.
3. **Carry metadata through `Send`.** Add an `index` to each worker payload and
   `WorkerState`, and return `f"[{index}] {summary}"` so the merged list stays
   ordered — a lesson in what the `Send` payload can carry.

## 7. Mastered when…
N documents process concurrently and synthesize correctly (faster than
sequential), and you can explain why the collecting field needs a reducer. Next:
**Project 33** composes whole graphs as nodes — **subgraphs** — so a supervisor
can delegate to entire *teams*, each its own encapsulated pipeline.
