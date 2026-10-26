# Project 36 — Capstone: autonomous multi-agent analyst · Deep Walkthrough

> The whole tier in one graph: **parallel researchers** gather angles on a
> business question (P32), an **analyst** synthesizes them, a **human approval
> gate** pauses before finalizing (P31) on top of a **checkpointer** (P30), a
> **writer** produces the report, and a **token/latency trace** (P35) records the
> run. Question in → human-approved report out. **You own LangGraph multi-agent.**

---

## 1. The mental model

Every Tier-4 primitive combines here into a single pipeline:

- **Fan-out (P32):** a conditional edge from `START` returns a list of `Send`
  objects — one researcher per *angle* (market demand, competition, risks,
  costs) — running concurrently.
- **Reduce:** their findings accumulate in a reducer list; the analyst reads all
  of them and synthesizes one analysis.
- **HITL (P31) + checkpointer (P30):** `interrupt_before=["write_report"]` pauses
  the graph *after* analysis so a human can approve. `MemorySaver` makes the
  pause/resume possible, keyed by `thread_id`.
- **Observability (P35):** every node appends a trace row (node, latency, out
  tokens) to a reducer field; the end prints a run summary.

```
   invoke({"question": q, "findings":[], "trace":[]}, config)
                         │
                   fan_out(state)  → [ Send("research", {question, angle}) for angle in ANGLES ]
         ┌───────────────┼───────────────┬───────────────┐
         ▼               ▼               ▼               ▼
  research(market)  research(compet.)  research(risks)  research(costs)   ◀── PARALLEL (haiku)
         │               │               │               │
         └── each appends {findings:[...], trace:[...]} ──┘   (reducers merge)
                         ▼
                   ┌──────────┐
                   │ analyze  │  opus synthesizes findings → analysis
                   └──────────┘
                         │
                 ║ INTERRUPT_BEFORE write_report ║  ─── graph PAUSES, state checkpointed
                         │                               human reads DRAFT ANALYSIS:
                         │                                 y → invoke(None, config) → resume
                         ▼                                 n → stop (report never written)
                   ┌──────────────┐
                   │ write_report │  opus turns approved analysis → executive report
                   └──────────────┘
                         │
                         ▼
                        END   → print report + (nodes run, total out tokens) from trace
```

Model tiering: cheap `claude-haiku-5-5` for the four researchers, strong
`claude-opus-5-5` for the analyst and the writer.

---

## 2. Code walkthrough (block by block)

### Config, angles, traced helper
```python
from langgraph.checkpoint.memory import MemorySaver
from langgraph.constants import Send
from langgraph.graph import END, START, StateGraph

ANALYST_MODEL = "claude-opus-5-5"
WORKER_MODEL = "claude-haiku-5-5"
ANGLES = ["market demand", "competition", "risks", "costs"]

def ask(model: str, system: str, user: str, max_tokens: int = 400):
    resp = client.messages.create(
        model=model, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text"), resp.usage
```
- `ANGLES` drives the fan-out — four researchers, one per angle. Change this list
  and the parallelism changes with it.
- `ask(...)` returns `(text, usage)` so every node can log tokens into the trace
  (the P35 pattern, inlined per node here).

### State — two reducer fields
```python
class State(TypedDict):
    question: str
    findings: Annotated[list[str], operator.add]
    analysis: str
    report: str
    trace: Annotated[list[dict], operator.add]

class WorkerState(TypedDict):
    question: str
    angle: str
```
- `findings` and `trace` are **both reducers** — the four parallel researchers
  each append one finding *and* one trace row, so both must concatenate rather
  than clobber (the P32 lesson, applied to two fields at once).
- `WorkerState` is the private payload each `Send` delivers to a researcher.

### fan_out — launch the researchers
```python
def fan_out(state: State):
    print(f"   [fan-out] {len(ANGLES)} parallel researchers")
    return [Send("research", {"question": state["question"], "angle": a}) for a in ANGLES]
```
- Returns one `Send("research", {...})` per angle → four concurrent `research`
  invocations, each with its own angle. Pure P32.

### research — a parallel worker that also traces
```python
def research(s: WorkerState) -> dict:
    t0 = time.time()
    text, usage = ask(WORKER_MODEL,
                      f"Research the '{s['angle']}' angle. 2-3 concise bullet points.",
                      s["question"])
    return {"findings": [f"### {s['angle']}\n{text}"],
            "trace": [{"node": f"research:{s['angle']}",
                       "latency_s": round(time.time() - t0, 2),
                       "out_tokens": usage.output_tokens}]}
```
- Appends one markdown-headed finding **and** one trace row. Both are
  single-element lists; the reducers merge all four workers' contributions.
- The trace node name embeds the angle (`research:risks`) so you can tell the
  four researchers apart in the summary.

### analyze — the synthesis (strong model)
```python
def analyze(state: State) -> dict:
    t0 = time.time()
    joined = "\n\n".join(state["findings"])
    text, usage = ask(ANALYST_MODEL,
                      "Synthesize the research into a clear analysis with a recommendation.",
                      f"QUESTION: {state['question']}\n\nFINDINGS:\n{joined}", 600)
    return {"analysis": text,
            "trace": [{"node": "analyze", "latency_s": round(time.time() - t0, 2),
                       "out_tokens": usage.output_tokens}]}
```
- Runs once, after all four researchers finish (the fan-in barrier). Reads the
  merged `findings` and produces the `analysis` the human will approve.

### write_report — gated behind approval
```python
def write_report(state: State) -> dict:
    t0 = time.time()
    text, usage = ask(ANALYST_MODEL,
                      "Turn the approved analysis into a tidy executive report.",
                      state["analysis"], 700)
    return {"report": text,
            "trace": [{"node": "write", "latency_s": round(time.time() - t0, 2),
                       "out_tokens": usage.output_tokens}]}
```
- This is the node the interrupt sits in front of — it runs **only after** the
  human says yes.

### build_graph — fan-out + barrier + HITL gate
```python
def build_graph(saver):
    g = StateGraph(State)
    g.add_node("research", research)
    g.add_node("analyze", analyze)
    g.add_node("write_report", write_report)
    g.add_conditional_edges(START, fan_out, ["research"])
    g.add_edge("research", "analyze")
    g.add_edge("analyze", "write_report")
    g.add_edge("write_report", END)
    # Pause after analysis so a human can approve before the report is written.
    return g.compile(checkpointer=saver, interrupt_before=["write_report"])
```
- `add_conditional_edges(START, fan_out, ["research"])` — the P32 fan-out.
- `research → analyze` — the fan-in barrier (analyze waits for all researchers).
- `compile(checkpointer=saver, interrupt_before=["write_report"])` — the P30+P31
  combination that makes the approval pause possible.

### main — run to the gate, approve, resume
```python
    graph = build_graph(MemorySaver())
    ...
    run += 1
    config = {"configurable": {"thread_id": f"analysis-{run}"}}

    # Run to the interrupt (after analyze, before write_report).
    graph.invoke({"question": q, "findings": [], "trace": []}, config)
    snap = graph.get_state(config)
    print(f"\n--- DRAFT ANALYSIS ---\n{snap.values['analysis']}\n----------------------")

    if not input("Approve and write the report? (y/n) ").strip().lower().startswith("y"):
        print("   [rejected — stopping]\n")
        continue

    result = graph.invoke(None, config)  # resume -> write_report
    print(f"\n=== FINAL REPORT ===\n{result['report']}\n====================")
    total = sum(r.get("out_tokens", 0) for r in result["trace"])
    print(f"(nodes run: {len(result['trace'])}, total out tokens: {total})\n")
```
- Each question gets a fresh `thread_id` (`analysis-1`, …).
- The first `invoke` runs fan-out → analyze and **stops at the interrupt**;
  `get_state` reads the paused `analysis` for the human to review.
- Reject = `continue` (report never written). Approve = `invoke(None, config)` to
  **resume** into `write_report`.
- The final summary reads the reducer `trace`: `len(...)` = nodes run (4
  researchers + analyze + write = 6), and sums `out_tokens` across them.

---

## 3. Running it

```bash
cd project_36_analyst_capstone
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. The analysis, report, latencies, and token
> counts vary; the pipeline order and the pause-for-approval are fixed.

```
Autonomous multi-agent analyst (parallel research + HITL + report).
Try: 'Should we launch a freemium tier for our note-taking app?'

question > Should we launch a freemium tier for our note-taking app?
   [fan-out] 4 parallel researchers

--- DRAFT ANALYSIS ---
Recommendation: launch a limited freemium tier, gated on storage and devices.
Market demand is strong among students and solo users; competitors (Notion,
Obsidian) already convert well from free tiers; the main risks are cannibalizing
paid plans and support load; costs are modest if free storage is capped...
----------------------
Approve and write the report? (y/n) y

=== FINAL REPORT ===
# Freemium Tier: Executive Recommendation

**Decision:** Proceed with a capped freemium tier.

## Why now
Demand from students and individual users is unmet by the current paid-only model...

## Risks & mitigations
- Cannibalization → gate power features (sync, unlimited storage) behind paid...
====================
(nodes run: 6, total out tokens: 842)
```

### What to notice
- `[fan-out] 4 parallel researchers` prints once; the four researchers run
  concurrently and their findings feed one analysis (fan-out → reduce).
- The graph **pauses** at `Approve and write the report?` — that's
  `interrupt_before=["write_report"]`. Answer `n` and the `=== FINAL REPORT ===`
  block never appears (the gated node didn't run).
- `nodes run: 6` = 4 researchers + analyze + write, counted from the reducer
  `trace`. That number *and* the token total are read back from observability,
  not hardcoded.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Only one `finding` / one trace row survives | A reducer dropped from `findings` or `trace` | Keep **both** as `Annotated[list[...], operator.add]` |
| `ValueError: ... requires a checkpointer` | `interrupt_before` without `checkpointer=` | Compile with `MemorySaver()` and `interrupt_before=["write_report"]` |
| Graph writes the report without asking | Interrupt node name wrong, or resumed unconditionally | `interrupt_before=["write_report"]`; only `invoke(None, config)` after a `y` |
| Resume restarts the whole pipeline | Passed the initial dict again instead of `None` | Resume with `graph.invoke(None, config)` |
| `KeyError: 'angle'` in `research` | `Send` payload doesn't match `WorkerState` | Send `{"question": ..., "angle": a}` |
| `nodes run` count looks wrong / `analyze` runs early | Missing the `research → analyze` barrier edge | Keep `add_edge("research", "analyze")` so analyze waits for all researchers |

---

## 6. Experiments (make it yours)

1. **Change the research angles.** Edit `ANGLES` (add "regulatory", "timing") and
   watch the fan-out scale and the analysis broaden — no other code changes.
2. **Make it durable.** Swap `MemorySaver` for `SqliteSaver.from_conn_string(...)`
   so you can quit after seeing the draft analysis and later resume the *same*
   `thread_id` to approve and write — HITL across process restarts.
3. **Add an edit gate.** On a `"edit"` answer, let the human rewrite the analysis
   with `graph.update_state(config, {"analysis": ...})` before resuming — fold
   Project 31's edit path into the capstone.

## 7. Mastered when…
The system autonomously produces a human-approved analytical report and you can
resume and trace any run — and you can point to exactly which earlier project
each piece came from (P30 checkpoint, P31 interrupt, P32 Send/reducer, P35
trace). **You own LangGraph multi-agent.** Tier 4 complete.
