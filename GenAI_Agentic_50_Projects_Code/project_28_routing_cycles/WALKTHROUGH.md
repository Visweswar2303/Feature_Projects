# Project 28 — Conditional routing + cycles · Deep Walkthrough

> A quality loop: generate a tagline, have a judge score it 1–10, and **retry
> until it passes or hits a max-steps guard**. This is the control flow —
> `add_conditional_edges`, a router function, and a cycle — that makes graphs
> more powerful than linear chains.

---

## 1. The mental model

Project 27 was a straight line. Real agents need two more things:

1. **Branching** — pick the next node based on the current state.
2. **Cycles** — route *back* to an earlier node to try again.

Both come from one primitive: **`add_conditional_edges(source, router, mapping)`**.
After `source` runs, the `router` function reads state and returns a **string
key**; the `mapping` translates that key into the next node (or `END`). If the
key maps back to a node we've already visited, that's a **cycle**.

The danger with cycles is non-termination, so every loop needs a **guard**. Here
the guard is a `steps` counter compared against `MAX_STEPS`.

```
 START
   │
   ▼
┌──────────┐        ┌────────┐
│ generate │ ─────▶ │ judge  │
└──────────┘        └────────┘
     ▲                   │
     │                   ▼
     │            route(state) ──┐   returns one of: "pass" / "retry" / "give_up"
     │                           │
     │   "retry"                 │   mapping = {"retry":"generate", "pass":END, "give_up":END}
     └───────────────────────────┤
                                 ├── "pass"     ──▶ END   (score ≥ THRESHOLD)
                                 └── "give_up"  ──▶ END   (steps ≥ MAX_STEPS)

 The "retry" arrow (judge → generate) is the CYCLE.
 The 3-way split (pass / retry / give_up) is the BRANCH.
```

Note the subtlety: the router returns a **third key** (`give_up`) that the
mapping routes to the *same* destination as `pass` (`END`). The number of router
keys is independent of the number of distinct targets.

---

## 2. Code walkthrough (block by block)

### Config & structured-output schema
```python
MODEL = "claude-opus-5-5"
THRESHOLD = 8
MAX_STEPS = 4
client = anthropic.Anthropic()

class Judged(BaseModel):
    score: int   # 1-10
    feedback: str
```
- `THRESHOLD` is the passing score; `MAX_STEPS` bounds the loop so a stubbornly
  low-scoring tagline can't spin forever.
- `Judged` is a Pydantic model used as a **JSON schema** for the judge's reply —
  forcing a parseable `{score, feedback}` instead of free prose.

### State
```python
class State(TypedDict):
    brief: str
    tagline: str
    score: int
    feedback: str
    steps: int
```
- All plain (overwrite) fields — each loop iteration *replaces* the previous
  tagline/score/feedback. `steps` is the loop counter the router guards on.

### Node — generate (uses prior feedback on retries)
```python
def generate(state: State) -> dict:
    hint = f"\nPrevious attempt scored {state.get('score', 0)}/10: {state.get('feedback','')}" \
        if state.get("tagline") else ""
    resp = client.messages.create(
        model=MODEL, max_tokens=120,
        system="Write ONE punchy marketing tagline (<= 10 words). Output only the tagline.",
        messages=[{"role": "user", "content": f"BRIEF: {state['brief']}{hint}"}],
    )
    tagline = "".join(b.text for b in resp.content if b.type == "text").strip()
    return {"tagline": tagline, "steps": state.get("steps", 0) + 1}
```
- On the **first** pass `state.get("tagline")` is empty → no hint. On a **retry**
  the previous score + feedback are fed back in, so each attempt is informed by
  the judge's critique. This closing of the loop is what makes the cycle useful.
- `steps` is incremented here — this is the counter the guard reads.

### Node — judge (structured scoring)
```python
def judge(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=150,
        system="Score the tagline 1-10 for the brief and give one line of feedback. JSON.",
        messages=[{"role": "user",
                   "content": f"BRIEF: {state['brief']}\nTAGLINE: {state['tagline']}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Judged.model_json_schema()}},
    )
    j = Judged.model_validate_json("".join(b.text for b in resp.content if b.type == "text"))
    print(f"   step {state['steps']}: '{state['tagline']}' -> {j.score}/10")
    return {"score": j.score, "feedback": j.feedback}
```
- `output_config` with a `json_schema` constrains the reply to the `Judged`
  shape; `model_validate_json` parses it into a typed object — no brittle regex.
- The `print` is the **per-step trace line** you watch in the terminal.

### The router — the control-flow brain
```python
def route(state: State) -> str:
    """3-way-ish branch: pass -> done, else retry if steps left, else give up."""
    if state["score"] >= THRESHOLD:
        return "pass"
    if state["steps"] >= MAX_STEPS:
        return "give_up"
    return "retry"
```
- A **router is a plain function returning a string** — one of the keys in the
  mapping. It performs no work and writes no state; it only *decides*.
- Order matters: a passing score wins even on the last allowed step.

### Wiring the branch + cycle
```python
def build_graph():
    g = StateGraph(State)
    g.add_node("generate", generate)
    g.add_node("judge", judge)
    g.add_edge(START, "generate")
    g.add_edge("generate", "judge")
    # Conditional edge forms both the branch AND the cycle (judge -> generate).
    g.add_conditional_edges("judge", route,
                            {"retry": "generate", "pass": END, "give_up": END})
    return g.compile()
```
- `generate → judge` is a plain edge (always).
- `add_conditional_edges("judge", route, mapping)` is the key line: after `judge`,
  call `route`, and jump to whatever the mapping says. `"retry" → "generate"`
  closes the loop; `"pass"` and `"give_up"` both exit at `END`.
- The mapping is also what LangGraph uses to validate reachable targets at
  compile time — every value must be a real node or `END`.

### Driver
```python
out = graph.invoke({"brief": brief, "steps": 0})
verdict = "PASSED" if out["score"] >= THRESHOLD else "gave up (max steps)"
print(f"\nFINAL ({verdict}): {out['tagline']}  [{out['score']}/10]\n")
```
- Seeds `steps=0`. The final state carries the last tagline and score; the
  verdict is recomputed from them.

---

## 3. Running it

```bash
cd project_28_routing_cycles
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Scores and taglines vary every time;
> whether it passes on step 1 or loops to `MAX_STEPS` depends on the model.

```
Quality loop (generate -> judge -> retry until good or max steps).
Try: 'eco-friendly running shoes for city commuters'

brief > eco-friendly running shoes for city commuters
   step 1: 'Run green, city-ready.' -> 6/10
   step 2: 'Tread lightly. Run the city, save the planet.' -> 7/10
   step 3: 'Green miles, zero guilt — your city, your pace.' -> 9/10

FINAL (PASSED): Green miles, zero guilt — your city, your pace.  [9/10]

brief > quit
bye
```

### What to notice
- One trace line **per loop iteration** — the cycle visibly runs `generate → judge`
  three times, each scored higher because the feedback was fed back in.
- It stopped at step 3 because `9 ≥ THRESHOLD (8)` → router returned `"pass"`.
- Had it never reached 8, you'd see exactly `MAX_STEPS` (4) lines and the verdict
  `gave up (max steps)` — the guard, not a passing score, ending the loop.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `KeyError` / `InvalidUpdateError` naming a nonexistent node at compile | Router returns a key not in the mapping, or mapping points at a misspelled node | Keys returned by `route` must all appear in the mapping; values must be real nodes or `END` |
| Graph loops forever / `GraphRecursionError` | Guard never triggers — `steps` not incremented, or `MAX_STEPS` check missing | Ensure `generate` bumps `steps` and `route` checks `steps >= MAX_STEPS` |
| Always "gives up", never passes | `THRESHOLD` set too high (e.g. 10) for the model to hit in `MAX_STEPS` | Lower `THRESHOLD` or raise `MAX_STEPS` |
| `ValidationError` parsing the judge reply | Model didn't return schema-valid JSON | Keep `output_config` json_schema; tighten the system prompt |
| Retries ignore feedback, tagline never improves | `generate` not reading `state["feedback"]` back in | Keep the `hint` branch that injects prior score + feedback |
| First run crashes on `state['steps']` | Forgot to seed `steps` | Pass `{"brief": brief, "steps": 0}` to `invoke` |

---

## 6. Experiments (make it yours)

1. **Force the loop to the guard.** Set `THRESHOLD = 10` and watch it run the
   full `MAX_STEPS` and report `gave up (max steps)` — proving the guard, not a
   pass, is what stops a cycle.
2. **Break the router on purpose.** Make `route` return `"revise"` (a key not in
   the mapping) and read the compile/runtime error, then fix it — that error
   message is one you'll meet often.
3. **Add a 4th outcome.** Introduce an `"escalate"` key when `score <= 2` that
   routes to a new `human_review` node, turning the 3-way branch into a 4-way.

## 7. Mastered when…
You can implement a bounded retry loop and a multi-way branch confidently, and
explain why every cycle needs a guard. Next: **Project 29** uses conditional
edges to build the **supervisor** pattern — a router *agent* that delegates to
worker nodes and loops until it decides to `FINISH`.
