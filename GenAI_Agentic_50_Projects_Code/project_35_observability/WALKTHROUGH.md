# Project 35 — Streaming + observability · Deep Walkthrough

> Stream per-node updates **live** with `graph.stream(stream_mode="updates")`, and
> record a **latency + token trace** for every node via a wrapper and a reducer
> field — so you can see which agent did what and what it cost. Observability is
> what has to exist before anyone trusts a multi-agent system.

---

## 1. The mental model

Until now you called `graph.invoke(...)` and got only the final state — a black
box in between. Two techniques open it up:

1. **Streaming.** `graph.stream(..., stream_mode="updates")` is a generator: it
   yields a `{node_name: update_dict}` chunk **as each node finishes**, so you
   watch the run progress node by node instead of waiting for the end.
2. **Tracing.** A thin wrapper around each node records its latency and token
   usage into a `trace` field, which is a **reducer list** so every node appends
   one row. Afterwards you print a per-node cost report and find the slowest node.

The project also notes that if you set `LANGSMITH_TRACING=true` +
`LANGSMITH_API_KEY`, LangGraph ships full hosted traces automatically — zero code
change. The hand-rolled trace here teaches the *concept* locally.

```
 build_graph wraps each node with _traced(name, fn):

   ┌──────────── _traced("draft", draft_fn) ─────────────┐
   │  t0 = now                                           │
   │  updates, usage = draft_fn(state)                   │
   │  updates["trace"] = [{node, latency_s, in, out}]    │  ← one row appended (reducer)
   │  return updates                                     │
   └─────────────────────────────────────────────────────┘

 START ─▶ outline ─▶ draft ─▶ polish ─▶ END     (plain linear 3-node pipeline)

 RUN A: graph.stream(stream_mode="updates")  → yields one chunk as each node finishes
          >> node 'outline' finished
          >> node 'draft'   finished
          >> node 'polish'  finished

 RUN B: graph.invoke(...)  → collect the full trace list, then print a report:
          node       latency   in    out
          outline      0.9s    12    88
          draft        1.4s    95   240
          polish       1.1s   255   260
          TOTAL        3.4s   362   588     slowest node: draft
```

---

## 2. Code walkthrough (block by block)

### State with a trace reducer
```python
class State(TypedDict):
    topic: str
    outline: str
    draft: str
    polished: str
    trace: Annotated[list[dict], operator.add]
```
- `trace` is `Annotated[list[dict], operator.add]` — a **reducer list of rows**.
  Each node appends exactly one `{node, latency_s, in_tokens, out_tokens}` dict,
  and the reducer assembles the full run log. (Same reducer idea as Project 27/32,
  now carrying observability data.)

### The tracing wrapper — the core idea
```python
def _traced(name: str, fn):
    """Wrap a node to record latency + token usage into state['trace']."""
    def node(state: State) -> dict:
        t0 = time.time()
        updates, usage = fn(state)
        updates["trace"] = [{
            "node": name,
            "latency_s": round(time.time() - t0, 2),
            "in_tokens": usage.input_tokens,
            "out_tokens": usage.output_tokens,
        }]
        return updates
    return node
```
- A **decorator-style wrapper**. It times the wrapped function, then stuffs a
  one-row trace entry into the node's update dict. This is why the inner node
  functions return a *tuple* `(updates, usage)` — the wrapper needs the `usage`
  object to pull token counts.
- The wrapper is model-agnostic: any node that returns `(updates, usage)` can be
  traced by wrapping it. That separation of "do the work" from "measure the work"
  is the lesson.

### The model call + the three node bodies
```python
def _call(system: str, user: str):
    resp = client.messages.create(
        model=MODEL, max_tokens=400, system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.usage          # note: returns usage too, for the tracer

def outline_fn(s: State):
    text, usage = _call("Give a 3-bullet outline for the topic.", s["topic"])
    return {"outline": text}, usage

def draft_fn(s: State):
    text, usage = _call("Write a short draft from this outline.", s["outline"])
    return {"draft": text}, usage

def polish_fn(s: State):
    text, usage = _call("Polish this draft.", s["draft"])
    return {"polished": text}, usage
```
- Each `*_fn` returns `(updates, usage)` — the shape the tracer expects. `_call`
  returns `resp.usage` alongside the text precisely so the tracer can log tokens.
- Model is `claude-haiku-5-5` throughout (cheap, and cost is what we're measuring).

### Wiring — wrap each node as it's added
```python
def build_graph():
    g = StateGraph(State)
    g.add_node("outline", _traced("outline", outline_fn))
    g.add_node("draft", _traced("draft", draft_fn))
    g.add_node("polish", _traced("polish", polish_fn))
    g.add_edge(START, "outline")
    g.add_edge("outline", "draft")
    g.add_edge("draft", "polish")
    g.add_edge("polish", END)
    return g.compile()
```
- `_traced("outline", outline_fn)` is what's registered as the node — so every
  node is automatically timed and token-logged. The graph itself is a plain
  3-node line.

### Run A — streaming live
```python
    final_state = None
    # stream_mode="updates" yields {node_name: update_dict} as each node finishes.
    for chunk in graph.stream({"topic": topic, "trace": []}, stream_mode="updates"):
        for node_name, update in chunk.items():
            print(f"   >> node '{node_name}' finished")
        final_state = chunk
```
- `graph.stream(...)` is iterated like a generator. With `stream_mode="updates"`
  each `chunk` is `{node_name: that_node's_update}` — so you print a `>> node X
  finished` line the instant each node completes. This is the "watch it run"
  half of observability.

### Run B — invoke, then print the trace report
```python
    result = graph.invoke({"topic": topic, "trace": []})
    print("\n--- OBSERVABILITY REPORT ---")
    total_in = total_out = total_t = 0
    for row in result["trace"]:
        print(f"   {row['node']:<9} {row['latency_s']:>5}s  "
              f"in={row['in_tokens']:<5} out={row['out_tokens']:<5}")
        total_in += row["in_tokens"]; total_out += row["out_tokens"]; total_t += row["latency_s"]
    print(f"   {'TOTAL':<9} {round(total_t,2):>5}s  in={total_in} out={total_out}")
    slowest = max(result["trace"], key=lambda r: r["latency_s"])
    print(f"   slowest node: {slowest['node']}")
    print("\n(Set LANGSMITH_TRACING=true + LANGSMITH_API_KEY for full hosted traces.)\n")
```
- A second **`invoke`** run collects the full `trace` list cleanly (the reducer
  has every node's row), then the code tallies totals and picks the slowest node
  with `max(..., key=latency_s)`. This is the "read it afterward" half.
- The closing line points at LangSmith for hosted tracing with no code change.

> Note: the program makes **two passes** over the graph (stream, then invoke), so
> it calls the model ~6 times total — fine for a demo, but something you'd
> consolidate in production.

---

## 3. Running it

```bash
cd project_35_observability
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

For hosted traces (optional, zero code change):
```bash
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY=lsv2_...
```

The topic is hardcoded (`"why sleep matters for athletes"`); the program runs
once and exits.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Latencies and token counts vary every time;
> the report layout and the per-node stream lines are fixed.

```
Streaming a 3-node graph for topic: 'why sleep matters for athletes'

   >> node 'outline' finished
   >> node 'draft' finished
   >> node 'polish' finished

--- OBSERVABILITY REPORT ---
   outline     0.91s  in=14    out=86
   draft        1.4s  in=92    out=232
   polish      1.12s  in=246   out=255
   TOTAL       3.43s  in=352   out=573
   slowest node: draft

(Set LANGSMITH_TRACING=true + LANGSMITH_API_KEY for full hosted traces.)
```

### What to notice
- The three `>> node 'X' finished` lines print **one at a time, in order** as the
  stream yields each chunk — you're watching the graph execute, not waiting for a
  single lump at the end.
- The report has **one row per node** because each wrapped node appended one trace
  entry (the reducer). `in_tokens` grows down the pipeline — each node feeds the
  previous node's output forward, so the prompt gets longer.
- `slowest node: draft` is computed, not guessed — this is how you'd spot the
  bottleneck worth optimizing in a bigger graph.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `trace` has only one row at the end | Dropped the `operator.add` reducer on `trace` | Keep `trace: Annotated[list[dict], operator.add]` |
| `ValueError: too many values to unpack` in the wrapper | A node body returned just `updates`, not `(updates, usage)` | Every traced node must return `(updates, usage)` |
| `AttributeError: 'dict' has no attribute 'input_tokens'` | Passed something other than `resp.usage` as `usage` | Return `resp.usage` from `_call` and thread it through |
| `graph.stream` prints nothing until the end | Treated it like `invoke` (not iterating) or wrong `stream_mode` | Iterate the generator with `stream_mode="updates"` |
| LangSmith traces don't appear | Env vars unset or misspelled | `LANGSMITH_TRACING=true` **and** `LANGSMITH_API_KEY` set before run |
| Report totals look doubled | Confusing the stream pass with the invoke pass | They're two separate runs by design; read totals from the `invoke` result |

---

## 6. Experiments (make it yours)

1. **Try other stream modes.** Switch to `stream_mode="values"` (full state each
   step) and `"debug"` and compare what each yields — learn which view you want
   when debugging.
2. **Add a cost column.** Extend each trace row with an estimated dollar cost
   from the token counts and a per-model rate, and total it in the report.
3. **Make a node slow on purpose.** Add a `time.sleep(2)` inside `draft_fn` and
   confirm the report's `slowest node` flips to `draft` — proving the latency
   measurement is real.

## 7. Mastered when…
You can watch a run live and later read its trace to explain every node's
decision and cost. Next: the capstone — **Project 36** combines *everything* in
Tier 4 (parallel fan-out, HITL approval, checkpointing, and a trace) into one
autonomous multi-agent analyst.
