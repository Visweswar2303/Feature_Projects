# Project 31 — Human-in-the-loop approvals · Deep Walkthrough

> Pause the graph **before** a risky action (sending an email), surface the draft
> to a human, let them **approve / edit / reject**, then resume. This is
> `interrupt_before` + `update_state` sitting on top of a checkpointer — the two
> together give an agent *controllable* autonomy.

---

## 1. The mental model

Project 30 let a graph pause and resume across process runs. This project uses
the *same* resume machinery to pause **on purpose**, mid-run, for a human.

`compile(interrupt_before=["send_email"])` tells LangGraph: run normally, but
**stop right before** the `send_email` node and return control to the caller.
The state is checkpointed at that boundary. The human then:

- reads the paused state (`graph.get_state(config)`),
- optionally **edits** it (`graph.update_state(config, {...})`),
- and **resumes** with `graph.invoke(None, config)` (the same "pass `None` to
  continue" trick from Project 30).

Because the interrupt sits *before* the dangerous node, the dangerous node never
runs without a human's say-so.

```
   invoke({"request": ...}, config)
        │
        ▼
   ┌──────────────┐          ┌─────────────────┐              ┌──────────────┐
 START ─▶ │ draft_email │ ─────▶  ║ INTERRUPT_BEFORE ║  ─ ─ ─ ─ ─ ▶ │  send_email  │ ─▶ END
        └──────────────┘          ║   send_email    ║   resume     └──────────────┘
          Claude writes            ╚═════════════════╝   invoke(None)   "sends" the email
          the draft                         │
                                            ▼  graph PAUSES, state checkpointed
                                   human decides:
                                     approve → invoke(None, config)            → send
                                     edit    → update_state(config, {draft})   → send edited
                                     reject  → do nothing (never resume)       → not sent
```

The checkpointer underneath is **`MemorySaver`** here (in-process) rather than
SqliteSaver — a HITL session lives inside one program run, so RAM is enough. But
*a checkpointer is mandatory*: interrupts are impossible without one.

---

## 2. Code walkthrough (block by block)

### Imports & config
```python
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()
```
- `MemorySaver` — the in-memory checkpointer. Same interface as SqliteSaver,
  just not durable across processes (fine for a live approval loop).

### State
```python
class State(TypedDict):
    request: str
    draft: str
    sent: bool
```
- `draft` is what the human reviews/edits; `sent` flips to `True` only inside the
  gated node.

### Node — draft_email (runs before the gate)
```python
def draft_email(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=400,
        system="Draft a short, professional email for the request. Output only the email.",
        messages=[{"role": "user", "content": state["request"]}],
    )
    return {"draft": "".join(b.text for b in resp.content if b.type == "text")}
```
- The only LLM call. It produces the draft, then the graph hits the interrupt
  before the next node.

### Node — send_email (the gated, "risky" action)
```python
def send_email(state: State) -> dict:
    # The "risky" action. In reality this would hit an email API.
    print("\n>>> SENDING EMAIL <<<")
    print(state["draft"])
    print(">>> (pretend it went out) <<<\n")
    return {"sent": True}
```
- Stands in for a real, irreversible side effect (an email API call). The whole
  point of the project is that this node runs **only after approval**.

### Compile with the interrupt
```python
def build_graph(saver):
    g = StateGraph(State)
    g.add_node("draft_email", draft_email)
    g.add_node("send_email", send_email)
    g.add_edge(START, "draft_email")
    g.add_edge("draft_email", "send_email")
    g.add_edge("send_email", END)
    # interrupt_before pauses the graph right before send_email runs.
    return g.compile(checkpointer=saver, interrupt_before=["send_email"])
```
- Two things make HITL work here: `checkpointer=saver` (state can be saved at the
  pause) and `interrupt_before=["send_email"]` (where to pause). The edges are a
  plain straight line; the interrupt is what breaks it.

### Driver — run to the interrupt
```python
    thread += 1
    config = {"configurable": {"thread_id": f"email-{thread}"}}

    # Run until the interrupt (before send_email).
    graph.invoke({"request": req, "sent": False}, config)
    snapshot = graph.get_state(config)
    draft = snapshot.values["draft"]

    print(f"\n--- PROPOSED EMAIL ---\n{draft}\n----------------------")
    choice = input("approve / edit / reject ? ").strip().lower()
```
- Each request gets a **fresh `thread_id`** (`email-1`, `email-2`, …) so
  approvals don't collide.
- `invoke(...)` returns **when it hits the interrupt** — `draft_email` has run,
  `send_email` has not. `get_state(config).values["draft"]` reads the paused
  state so the human can see the proposed email.

### Reject / edit / approve
```python
    if choice.startswith("r"):
        print("   [rejected — not sent]\n")
        continue                          # never resume → send_email never runs
    if choice.startswith("e"):
        print("Enter the revised email (end with an empty line):")
        lines = []
        while True:
            ln = input()
            if ln == "":
                break
            lines.append(ln)
        # Edit the persisted state before resuming.
        graph.update_state(config, {"draft": "\n".join(lines)})

    # Resume: passing None continues from the interrupt point.
    graph.invoke(None, config)
```
- **Reject** = `continue` without resuming. Control leaves the request; the gated
  node is skipped entirely. Nothing is sent.
- **Edit** = `graph.update_state(config, {"draft": ...})` writes a new draft into
  the checkpointed state *before* resuming. This is the key API: you mutate the
  paused state, and the resumed node (`send_email`) sees your edited value.
- **Approve** (and the edit path too) falls through to `graph.invoke(None, config)`
  — pass `None` to **resume** from the interrupt; `send_email` now runs.

---

## 3. Running it

```bash
cd project_31_human_in_loop
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. The drafted email text varies; the
> pause/approve control flow is what's fixed.

**Approve path:**
```
HITL email agent. It drafts, PAUSES for your approval, then sends.

request > Email my manager asking for Friday off.

--- PROPOSED EMAIL ---
Subject: Request for Friday Off

Hi [Manager], I'd like to request this Friday off for a personal matter...
----------------------
approve / edit / reject ? approve

>>> SENDING EMAIL <<<
Subject: Request for Friday Off

Hi [Manager], I'd like to request this Friday off for a personal matter...
>>> (pretend it went out) <<<
```

**Edit path:**
```
approve / edit / reject ? edit
Enter the revised email (end with an empty line):
Subject: Friday PTO
Hi Dana — taking Friday as PTO, back Monday. Thanks!

>>> SENDING EMAIL <<<
Subject: Friday PTO
Hi Dana — taking Friday as PTO, back Monday. Thanks!
>>> (pretend it went out) <<<
```

**Reject path:**
```
approve / edit / reject ? reject
   [rejected — not sent]
```

### What to notice
- The `>>> SENDING EMAIL <<<` block appears **only** on approve/edit — on reject
  the gated node never runs. The interrupt genuinely gates the side effect.
- On the **edit** path the *sent* email is **your** rewritten text, not the
  model's — proof that `update_state` changed the persisted draft before resume.
- There's a visible pause at the `approve / edit / reject ?` prompt: that's the
  graph suspended at the interrupt, waiting on a human.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ValueError: interrupt ... requires a checkpointer` | Compiled with `interrupt_before` but no `checkpointer=` | Pass `checkpointer=MemorySaver()` to `compile` |
| Graph runs straight through, never pauses | `interrupt_before` missing or names the wrong node | `interrupt_before=["send_email"]` with the exact node name |
| Edits don't take effect on the sent email | Mutated a local dict instead of `update_state` | Call `graph.update_state(config, {"draft": ...})` before resuming |
| Resume re-runs from the start / `KeyError` | Passed the initial dict again instead of `None` | Resume with `graph.invoke(None, config)` |
| Second request reuses the first's state | Same `thread_id` across requests | Use a fresh id per request (`email-{thread}`) |
| Reject still sends the email | Fell through to `invoke(None, config)` | On reject, `continue` without resuming |

---

## 6. Experiments (make it yours)

1. **Add a second gate.** Insert an `interrupt_before=["draft_email", send...]`
   or a new `confirm_recipient` node and pause there too — practice multiple
   approval points in one run.
2. **Make it durable.** Swap `MemorySaver` for `SqliteSaver.from_conn_string(...)`
   (Project 30) so you can quit the program, restart, and still resume a pending
   approval by its `thread_id`.
3. **Log the decision.** Add an `approved_by`/`decision` field and `update_state`
   it on each path, then print the final state — an audit trail of who approved
   what.

## 7. Mastered when…
A destructive action proceeds only after explicit human approval, and edits made
with `update_state` take effect on resume. You can also explain why HITL is
impossible without a checkpointer. Next: **Project 32** scales the *other*
direction — running many agents **in parallel** with the `Send` API and merging
their results with a reducer.
