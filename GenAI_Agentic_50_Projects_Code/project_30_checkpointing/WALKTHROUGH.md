# Project 30 — Checkpointing + persistence · Deep Walkthrough

> Attach a **SqliteSaver** checkpointer so a graph can pause, persist its state
> to disk, and **resume** later — keyed by a `thread_id`. Run it twice with the
> same id and it won't redo completed steps. This is pure graph mechanics: **no
> API key needed**.

---

## 1. The mental model

So far every `invoke` ran a graph from scratch and threw the state away. A
**checkpointer** changes that: after each **super-step** (one tick of the graph),
LangGraph serializes the current state and writes it to a store, filed under a
`thread_id`. On the next `invoke` with that same id, the graph **loads** the last
checkpoint and continues from there instead of restarting.

`thread_id` is the session key — different ids are independent timelines; the
same id is a resumable, durable run. The store here is **SQLite on disk**
(`checkpoints.sqlite`), so state survives the process exiting entirely.

```
            config = {"configurable": {"thread_id": "mythread"}}
                                   │
                                   ▼
   ┌──────────────────────── SqliteSaver (checkpoints.sqlite) ───────────────────────┐
   │  thread "mythread":  [ckpt after a] → [ckpt after b] → [ckpt after c]            │
   └──────────────────────────────────────────────────────────────────────────────────┘
        ▲ writes a checkpoint          ▲                       ▲
        │ after each super-step        │                       │
 START ─┴─▶ step_a ───▶ step_b ───▶ step_c ───▶ END
            count+1      count+1      count+1

 RUN 1 (fresh):   get_state → empty  → invoke(initial) → a,b,c run → count=3, saved
 RUN 2 (same id): get_state → count=3 → invoke(None)   → nothing to do → count=3
                  (resumes from the saved checkpoint; completed steps are NOT re-run)
```

The key API moves: compile with `checkpointer=saver`, read prior state with
`graph.get_state(config)`, and **resume by passing `None` as the input** (vs. a
dict for a fresh start).

---

## 2. Code walkthrough (block by block)

### Imports — note what's absent
```python
import sys, time
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

DB_PATH = "checkpoints.sqlite"
```
- **No `anthropic`, no API key.** This project is about the persistence engine,
  not the model. `SqliteSaver` is the on-disk checkpointer.

### A trivial, deterministic state
```python
class State(TypedDict):
    count: int
    done_steps: list[str]
```
- Deliberately boring so you can *see* persistence: `count` should end at 3 and
  `done_steps` at `["a","b","c"]` after a full run.

### Three identical steps (with a visible side effect)
```python
def step_a(state: State) -> dict:
    time.sleep(0.3)
    print("   ran step_a")
    return {"count": state["count"] + 1, "done_steps": state["done_steps"] + ["a"]}
# step_b, step_c are the same with "b" / "c"
```
- The `print("ran step_X")` is the tell: on a resumed run you should **not** see
  these lines for already-completed steps.
- `time.sleep(0.3)` gives you a window to Ctrl-C mid-run and test crash recovery.

### The checkpointer context manager
```python
def main() -> None:
    thread_id = sys.argv[1] if len(sys.argv) > 1 else "demo"
    config = {"configurable": {"thread_id": thread_id}}

    with SqliteSaver.from_conn_string(DB_PATH) as saver:
```
- The `thread_id` comes from the **command line** (`python main.py mythread`),
  defaulting to `"demo"`. This is how you pick which timeline to run/resume.
- `config` wraps it in the exact shape LangGraph expects:
  `{"configurable": {"thread_id": ...}}`. Every stateful call takes this config.
- `SqliteSaver.from_conn_string(DB_PATH)` opens the DB; the `with` block ensures
  it's closed cleanly.

### Compile *with* the checkpointer
```python
        g = StateGraph(State)
        g.add_node("a", step_a); g.add_node("b", step_b); g.add_node("c", step_c)
        g.add_edge(START, "a"); g.add_edge("a", "b")
        g.add_edge("b", "c"); g.add_edge("c", END)
        graph = g.compile(checkpointer=saver)
```
- The only difference from a plain graph is `compile(checkpointer=saver)`. That
  single argument turns on persistence for every run of this graph.

### Inspect prior state before running
```python
        existing = graph.get_state(config)
        if existing.values:
            print(f"[resuming thread '{thread_id}' from checkpoint: "
                  f"count={existing.values.get('count')}, "
                  f"done={existing.values.get('done_steps')}]")
        else:
            print(f"[fresh start for thread '{thread_id}']")
```
- `graph.get_state(config)` returns a snapshot. `.values` is the saved state dict
  (empty on a brand-new thread). This is how you *read* what's persisted without
  running anything.

### Fresh vs. resume — the crucial line
```python
        initial = None if existing.values else {"count": 0, "done_steps": []}
        result = graph.invoke(initial, config)
```
- **If a checkpoint exists, pass `None`** — that tells LangGraph "resume from the
  saved state," not "start over." If none exists, pass the seed state.
- `config` is passed to `invoke` so the run reads/writes the right thread.

### Report
```python
        print(f"\nFINAL state for '{thread_id}': count={result['count']}, "
              f"steps={result['done_steps']}")
        print("Tip: run again with the same thread id — it won't redo completed steps.\n")
```

---

## 3. Running it

**No API key required** — this is pure graph mechanics. The `thread_id` is a CLI
argument.

```bash
cd project_30_checkpointing
pip install -r requirements.txt

python main.py mythread     # RUN 1: fresh — runs a, b, c and checkpoints
python main.py mythread     # RUN 2: SAME id — resumes from saved state (no re-run)
python main.py other        # a DIFFERENT thread → starts fresh again
```

To test **crash recovery**: start `python main.py crashtest`, hit **Ctrl-C**
during one of the 0.3 s sleeps, then re-run `python main.py crashtest` — it
resumes from the last completed step. Delete `checkpoints.sqlite` to reset all
threads.

---

## 4. Expected output (illustrative)

> Illustrative only — but this project is deterministic, so a real run matches
> this closely (there's no model involved).

**Run 1 — fresh start:**
```
[fresh start for thread 'mythread']
   ran step_a
   ran step_b
   ran step_c

FINAL state for 'mythread': count=3, steps=['a', 'b', 'c']
Tip: run again with the same thread id — it won't redo completed steps.
```

**Run 2 — same id, resumes:**
```
[resuming thread 'mythread' from checkpoint: count=3, done=['a', 'b', 'c']]

FINAL state for 'mythread': count=3, steps=['a', 'b', 'c']
Tip: run again with the same thread id — it won't redo completed steps.
```

### What to notice
- Run 2 prints the `[resuming ...]` banner with `count=3` — it **loaded** the
  saved state via `get_state`.
- Run 2 shows **no `ran step_X` lines**: the graph had already completed, so
  passing `None` resumed at the end and re-ran nothing. That silence is the whole
  point of checkpointing.
- `count` stays `3` across runs — it did **not** climb to 6, because completed
  steps are not re-executed.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Every run re-runs all steps / `count` keeps climbing | Passing the seed dict instead of `None` on resume | Pass `None` when `get_state(config).values` is non-empty |
| `ValueError: Checkpointer requires ... thread_id` | `invoke` called without the `configurable.thread_id` config | Always pass `config={"configurable": {"thread_id": ...}}` |
| State never persists between process runs | Compiled without `checkpointer=`, or used in-memory `MemorySaver` | Compile with `SqliteSaver.from_conn_string(DB_PATH)` |
| `sqlite3` / "database is locked" | Two processes hitting the same file, or saver not closed | Use the `with SqliteSaver(...)` context; run one process at a time |
| All threads share/overwrite state | Reusing one `thread_id` for unrelated runs | Use a distinct id per logical session |
| Want a clean slate but state persists | Old `checkpoints.sqlite` on disk | Delete the file (or use a new `thread_id`) |

---

## 6. Experiments (make it yours)

1. **Prove the resume.** Run the same id twice and confirm the `ran step_X` lines
   appear only the first time — the clearest demonstration of "don't redo work."
2. **Crash mid-run.** Ctrl-C during a `time.sleep`, then re-run the same id and
   watch it pick up from the last completed step rather than from `a`.
3. **Inspect history.** After a run, call `graph.get_state_history(config)` in a
   small script and print each checkpoint's `.values` to see the state snapshot
   taken after every super-step.

## 7. Mastered when…
You can stop an agent and resume it exactly where it left off, and you can
explain the roles of `thread_id`, `checkpointer=`, and passing `None` to resume.
This durability is the prerequisite for the next project: **Project 31** adds
**`interrupt_before`** on top of a checkpointer to pause for human approval, read
the paused state, and `update_state` before resuming.
