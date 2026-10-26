# Project 14 — Plan-and-Execute Agent · Deep Walkthrough

> Separate **thinking** from **doing**. A strong *planner* model breaks the goal
> into ordered steps; a cheaper, faster *executor* model runs each step with
> tools. When a step surprises us, the planner re-plans the remaining work. Your
> first explicit model tiering.

---

## 1. The mental model

A single model doing everything wastes capability on easy steps and sometimes
lacks a coherent strategy. Plan-and-execute splits the job across two tiers:

```
   goal
    │
  PLANNER (claude-opus-5-5) ──▶ ["step 1", "step 2", "step 3", …]
    │                                         │
    │                      ┌──────────────────┘
    ▼                      ▼  for each step
  (re-plan if a step   EXECUTOR (claude-haiku-5-5)
   returns ERROR,      runs ONE step, with calculator tool
   capped MAX_REPLANS)        │
    ▲──────────────────── result ──▶ appended to running context
    │
  PLANNER synthesizes a final answer from the work log
```

The lessons:
- **Model tiering** — spend the expensive model on *planning and synthesis*, the
  cheap one on *execution*. Most steps don't need the strongest model.
- **Re-planning** — the plan is a hypothesis; when reality (a step result)
  diverges, revise the remaining steps instead of charging ahead.
- Structured output (Project 4) gives a clean step list to iterate over.

---

## 2. Code walkthrough (block by block)

### Two models, named by role
```python
PLANNER_MODEL = "claude-opus-5-5"     # stronger: planning/decomposition
EXECUTOR_MODEL = "claude-haiku-5-5"   # cheaper/faster: run individual steps
MAX_REPLANS = 2
```
- The whole point in two lines: planning gets the capable model, execution gets
  the cheap/fast one. `MAX_REPLANS` bounds how many times reality can force a
  rewrite before we stop.

### The plan schema and planner
```python
class Plan(BaseModel):
    steps: list[str]

def make_plan(client, goal: str, note: str = "") -> list[str]:
    extra = f"\nReconsider given this result:\n{note}" if note else ""
    resp = client.messages.create(
        model=PLANNER_MODEL, max_tokens=600,
        system="You are a planner. Break the goal into 3-6 concrete, ordered steps.",
        messages=[{"role": "user", "content": f"GOAL: {goal}{extra}\nReturn JSON steps[]."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Plan.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Plan.model_validate_json(raw).steps
```
- `make_plan` does double duty: with no `note` it produces the *initial* plan;
  with a `note` (a failing step's result) it **re-plans**, told to reconsider.
- `output_config` pins the output to `Plan`, so you get a clean `list[str]` rather
  than parsing numbered prose.

### The executor — a mini ReAct loop on the cheap model
```python
def execute_step(client, step: str, context: str) -> str:
    messages = [{"role": "user",
                 "content": f"CONTEXT SO FAR:\n{context}\n\nDO THIS STEP ONLY: {step}"}]
    for _ in range(4):
        resp = client.messages.create(
            model=EXECUTOR_MODEL, max_tokens=512, tools=CALC_TOOL, messages=messages
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                try:
                    out = str(_calc(b.input["expression"]))
                except Exception as e:
                    out = f"ERROR: {e}"
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
        messages.append({"role": "user", "content": results})
    return "[step did not finish]"
```
- Each step gets the **running context** plus a sharp instruction: *do this step
  only*. Scoping keeps the cheap model focused.
- It's the Project 9 tool loop in miniature — but on `EXECUTOR_MODEL`, with just
  the `calculator` tool and a 4-iteration cap. The calculator failure returns
  `"ERROR: …"` as data (same discipline as Project 12).

### The orchestrator: execute, detect failure, re-plan
```python
def plan_and_execute(client, goal: str) -> str:
    steps = make_plan(client, goal)
    print(f"   plan: {steps}")
    context, replans, i = "", 0, 0
    while i < len(steps):
        step = steps[i]
        result = execute_step(client, step, context)
        print(f"   [{i+1}/{len(steps)}] {step}\n        -> {result}")
        context += f"\nStep: {step}\nResult: {result}\n"

        if "ERROR" in result and replans < MAX_REPLANS:
            replans += 1
            print("        ! step failed — re-planning remaining work")
            steps = steps[: i + 1] + make_plan(client, goal, note=result)
        i += 1
    ...
```
- The `context` string is the **shared memory** between steps — each result is
  appended so later steps can build on earlier ones.
- Re-planning on `"ERROR"`: it keeps the steps already done (`steps[:i+1]`) and
  replaces the *remaining* ones with a freshly planned tail, seeded with the
  failing result as `note`. Bounded by `MAX_REPLANS`.

### Final synthesis — back to the strong model
```python
resp = client.messages.create(
    model=PLANNER_MODEL, max_tokens=600,
    system="Synthesize a final answer from the executed steps.",
    messages=[{"role": "user", "content": f"GOAL: {goal}\n\nWORK LOG:\n{context}"}],
)
return "".join(b.text for b in resp.content if b.type == "text")
```
- The executor produced fragments; the **planner model** stitches the work log
  into one coherent answer. Expensive model for the parts that need judgment
  (plan + synthesis), cheap model for the grind.

| Stage | Model | Why |
|-------|-------|-----|
| plan / re-plan | `claude-opus-5-5` | decomposition needs strategy |
| execute each step | `claude-haiku-5-5` | narrow, tool-backed, cost-sensitive |
| final synthesis | `claude-opus-5-5` | coherent write-up from fragments |

---

## 3. Running it

```bash
cd project_14_plan_execute
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
`requirements.txt` includes `pydantic>=2.0`. Enter a multi-part goal at `goal >`.
The suggested goal is arithmetic so the executor's `calculator` tool gets used.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The planner's wording and the number of
> steps vary; this shows the plan → execute → synthesize flow.

```
Plan-and-execute agent (strong planner + cheap executor).
Try: 'Compute the total cost of 3 items at $12.50, 2 at $4, plus 8% tax.'

goal > Compute the total cost of 3 items at $12.50, 2 at $4, plus 8% tax.

   plan: ['Compute cost of 3 items at $12.50', 'Compute cost of 2 items at $4',
          'Sum the subtotals', 'Add 8% tax to the subtotal']
   [1/4] Compute cost of 3 items at $12.50
        -> 3 * 12.50 = 37.5
   [2/4] Compute cost of 2 items at $4
        -> 2 * 4 = 8
   [3/4] Sum the subtotals
        -> 37.5 + 8 = 45.5
   [4/4] Add 8% tax to the subtotal
        -> 45.5 * 1.08 = 49.14

FINAL > The subtotal is $45.50 (3 x $12.50 = $37.50 plus 2 x $4 = $8.00). Adding
8% tax brings the total to $49.14.

goal > quit
```

### What to notice
- The **planner** emitted 4 ordered steps up front; the **executor** ran each one,
  reaching for the `calculator` tool to avoid mental math.
- Each step's result flows into `context`, so step 3 can sum what steps 1–2
  produced. The context string *is* the hand-off between tiers.
- On a clean run there's no re-plan line. Introduce an impossible step and you'd
  see `! step failed — re-planning remaining work`.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ValidationError` on the plan | planner returned prose, not schema JSON | keep `output_config`; confirm SDK supports `json_schema` output |
| Steps too vague to execute | planner system prompt too loose | demand "concrete, ordered steps" (as written) and fewer of them |
| `[step did not finish]` | executor hit its 4-iteration cap | raise the inner range, or simplify the step |
| Re-plans forever | `"ERROR"` keeps appearing and `MAX_REPLANS` too high | lower `MAX_REPLANS`, or fix the impossible step |
| Wrong math | executor skipped the calculator | strengthen the step wording to force tool use |
| Model-not-found on `claude-haiku-5-5` | executor model id unavailable to your key | set `EXECUTOR_MODEL` to a model you can access |

---

## 6. Experiments (make it yours)

1. **Force a re-plan.** Add an impossible or contradictory clause to the goal
   (e.g. "…then divide by the number of moons of a fictional planet"). Watch a
   step return `ERROR` and the planner rewrite the remaining steps — the mastery
   check.
2. **Collapse the tiers.** Set `EXECUTOR_MODEL = PLANNER_MODEL` and compare
   latency/cost (and `response.usage` if you print it) on the same goal. Quantify
   what tiering saves.
3. **Give the executor a second tool.** Add the `current_time` tool from Project 9
   and a goal that needs it ("…and stamp the quote with today's date"); confirm
   the planner routes a step to it.

## 7. Mastered when…
The agent completes a multi-step goal and **visibly re-plans** when a step fails,
with the expensive model confined to planning and synthesis. Next: **Project 15**
gives the agent memory that *survives restarts* — salient facts embedded into a
FAISS index on disk and recalled into the prompt in later sessions.
