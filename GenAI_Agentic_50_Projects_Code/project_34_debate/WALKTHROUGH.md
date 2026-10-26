# Project 34 — Debate / critic-generator · Deep Walkthrough

> Two agents with opposing roles improve an answer through **adversarial
> collaboration**: a *Proposer* answers, a *Skeptic* attacks it, the proposer
> revises, and a *Judge* decides whether they've converged. Bounded rounds. This
> is Project 13's reflection pattern lifted to the multi-agent level.

---

## 1. The mental model

A single model tends to agree with itself. Debate breaks that by giving two
agents **conflicting objectives**: the Proposer wants the answer to be *right*,
the Skeptic wants to find where it's *wrong*. Iterating between them surfaces
flaws a one-shot answer would miss. A neutral Judge then decides whether the
critique still finds substantive problems — if not, they've **converged**.

This is Project 28's cycle-with-a-guard, but the loop now has three distinct
roles and a two-part stop condition: **converged OR out of rounds**.

```
 START
   │
   ▼
┌──────────┐    ┌────────────┐    ┌────────┐
│ propose  │ ─▶ │  criticize │ ─▶ │ judge  │
└──────────┘    └────────────┘    └────────┘
     ▲         Proposer answers /     Skeptic finds     Judge → {converged, reason} (JSON)
     │         revises using the      flaws / errors           │
     │         skeptic's critique                              ▼
     │                                              route(state)
     │   "propose"                                       │
     └───────────────────────────────────────────────────┤  mapping = {"propose":"propose", END:END}
                                                           │
                             NOT converged AND round<MAX ──┘
                             converged OR round>=MAX_ROUNDS ─▶ END

 The judge→propose arrow is the DEBATE CYCLE.
 Stop when the judge says converged, OR after MAX_ROUNDS (3) — whichever first.
```

A subtlety in the code: the router can return the literal `END` constant as a
mapping **key** (not just a value) — `{"propose": "propose", END: END}`.

---

## 2. Code walkthrough (block by block)

### Config, helper, verdict schema
```python
MODEL = "claude-opus-5-5"
MAX_ROUNDS = 3

def ask(system: str, user: str, max_tokens: int = 500) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")

class Verdict(BaseModel):
    converged: bool
    reason: str
```
- All three roles share one strong model — debate quality needs it on both sides.
- `MAX_ROUNDS = 3` bounds the loop (and guards against the Skeptic *never* being
  satisfied). `Verdict` forces the judge into a clean `{converged, reason}`.

### State
```python
class State(TypedDict):
    question: str
    answer: str
    critique: str
    round: int
    converged: bool
```
- Plain fields — each round **overwrites** `answer`/`critique`. `round` is the
  loop counter; `converged` is the judge's latest boolean verdict.

### propose — answer, or revise against the critique
```python
def propose(state: State) -> dict:
    if state.get("answer"):
        prompt = (f"QUESTION: {state['question']}\nYOUR PRIOR ANSWER:\n{state['answer']}\n"
                  f"SKEPTIC'S CRITIQUE:\n{state['critique']}\nRevise to address it.")
    else:
        prompt = state["question"]
    ans = ask("You are the Proposer. Give the best, well-reasoned answer.", prompt)
    print(f"   [proposer r{state.get('round',0)+1}] answered")
    return {"answer": ans, "round": state.get("round", 0) + 1}
```
- **Round 1** (no prior answer): just answer the question.
- **Later rounds**: the prompt includes the prior answer *and* the skeptic's
  critique, with an explicit "Revise to address it." This feedback loop is what
  makes successive answers better.
- Increments `round` — the counter the guard reads.

### criticize — the adversary
```python
def criticize(state: State) -> dict:
    crit = ask(
        "You are a sharp Skeptic. Find real flaws, missing cases, or errors in the "
        "answer. Be specific. If it is genuinely solid, say so briefly.",
        f"QUESTION: {state['question']}\nANSWER:\n{state['answer']}",
    )
    print(f"   [skeptic r{state['round']}] critiqued")
    return {"critique": crit}
```
- The Skeptic is told to be specific and to *concede* when the answer is actually
  solid — that concession is what lets the Judge declare convergence rather than
  the two bickering forever.

### judge — structured convergence verdict
```python
def judge(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=200,
        system="Decide if the answer is now solid and the critique no longer finds "
               "substantive flaws. JSON: converged (bool), reason.",
        messages=[{"role": "user",
                   "content": f"ANSWER:\n{state['answer']}\n\nCRITIQUE:\n{state['critique']}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Verdict.model_json_schema()}},
    )
    v = Verdict.model_validate_json("".join(b.text for b in resp.content if b.type == "text"))
    print(f"   [judge] converged={v.converged} ({v.reason[:60]}...)")
    return {"converged": v.converged}
```
- A neutral third agent reads the latest answer + critique and returns a typed
  `converged` boolean. Separating the judge from the two debaters avoids either
  side grading its own work.

### route — two-part stop condition
```python
def route(state: State) -> str:
    if state["converged"] or state["round"] >= MAX_ROUNDS:
        return END
    return "propose"
```
- Stop if **either** the judge converged **or** we've used all rounds. Otherwise
  loop back to `propose`. Note it returns the `END` constant directly.

### Wiring the debate cycle
```python
def build_graph():
    g = StateGraph(State)
    g.add_node("propose", propose)
    g.add_node("criticize", criticize)
    g.add_node("judge", judge)
    g.add_edge(START, "propose")
    g.add_edge("propose", "criticize")
    g.add_edge("criticize", "judge")
    g.add_conditional_edges("judge", route, {"propose": "propose", END: END})
    return g.compile()
```
- Linear within a round: `propose → criticize → judge`. The conditional edge off
  `judge` either loops back to `propose` (another round) or exits. The mapping
  uses `END` as both a key and a value — a legal LangGraph idiom.

### Driver
```python
out = graph.invoke({"question": q, "round": 0})
print(f"\nFINAL ANSWER (after {out['round']} round(s)):\n{out['answer']}\n")
```
- Seeds `round=0`; reports how many rounds it actually took.

---

## 3. Running it

```bash
cd project_34_debate
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Whether it converges in 1 round or runs to
> `MAX_ROUNDS` depends on the question and the model. The trace shape is fixed.

```
Debate agent (proposer vs skeptic, judged to convergence).
Try: 'Is it always better to use microservices over a monolith?'

question > Is it always better to use microservices over a monolith?
   [proposer r1] answered
   [skeptic r1] critiqued
   [judge] converged=False (Ignores operational cost and team-size tradeoffs...)
   [proposer r2] answered
   [skeptic r2] critiqued
   [judge] converged=True (Now covers team size, ops overhead, and data consist...)

FINAL ANSWER (after 2 round(s)):
No — it depends. Microservices help large teams scale independently and isolate
failure domains, but they add operational and data-consistency cost that a
monolith avoids. Prefer a modular monolith until clear scaling or team-autonomy
pressures justify the overhead.
```

### What to notice
- Each round is a **`proposer → skeptic → judge`** triple in the trace — the
  cycle running once per round.
- Round 1's `converged=False` (with the skeptic's flaw) drove a **revision** in
  round 2; the round-2 answer addresses that specific critique. That's the
  adversarial loop working.
- It stopped at round 2 because the judge said `converged=True`. If it hadn't,
  you'd see exactly 3 rounds (`MAX_ROUNDS`) and then stop regardless — watch for
  the Skeptic agreeing too fast (sycophancy) ending it in 1 round.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `GraphRecursionError` / never stops | Guard removed — relying only on `converged` | Keep `round >= MAX_ROUNDS` in `route`; `propose` must bump `round` |
| Converges in round 1 every time (no real debate) | Skeptic is sycophantic / too agreeable | Strengthen the Skeptic prompt ("find real flaws"); raise the Judge's bar |
| Never converges, always 3 rounds | Judge criteria too strict, or answer genuinely contested | Loosen the Judge prompt, or accept the `MAX_ROUNDS` cutoff |
| `ValidationError` on the judge reply | Non-JSON verdict | Keep `output_config` json_schema on the judge call |
| Round 2 answer ignores the critique | `propose` not injecting prior answer + critique | Keep the `if state.get("answer")` revise-prompt branch |
| Compile error on the conditional edge | Mapping key/value mismatch | Use `{"propose": "propose", END: END}` exactly (import `END`) |

---

## 6. Experiments (make it yours)

1. **Single-shot vs. debate.** Ask the same hard question with `MAX_ROUNDS = 1`
   (effectively one answer) and then with 3; compare the final answers to see
   whether debate measurably improved it.
2. **Tune the adversary.** Make the Skeptic harsher ("assume the answer is wrong;
   prove it") and watch convergence take more rounds — a dial on rigor.
3. **Add a third debater.** Introduce an `optimist` node between skeptic and judge
   that defends the answer, turning 1-vs-1 into a panel; adjust the cycle edges.

## 7. Mastered when…
Debate measurably improves answers on hard reasoning versus a single agent, you
can bound the rounds, and you can spot sycophancy (converging too fast). Next:
**Project 35** adds **observability** — `graph.stream` for live per-node events
and a latency/token trace so you can see and cost every step.
