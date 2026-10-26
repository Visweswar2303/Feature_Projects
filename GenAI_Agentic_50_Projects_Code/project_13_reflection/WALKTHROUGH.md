# Project 13 — Reflection Agent · Deep Walkthrough

> A quality loop: the agent drafts, **critiques its own draft** against an
> explicit rubric (producing a pass/fail + issues), and revises if it failed —
> bounded by a maximum number of rounds. Your first agentic self-improvement loop.

---

## 1. The mental model

A first draft is rarely a model's best work. Reflection makes the model its own
editor: generate → judge against a *rubric* → fix → judge again. The rubric is
the whole trick — a vague rubric yields vague critique, which yields no real
improvement.

```
   draft ──▶ critique(rubric) ──▶ passed?
     ▲                              │
     │                         no   │  yes
     │                              ▼   ▼
   revise(issues) ◀─────────────── ──▶ return text
     (loop, capped by MAX_ROUNDS)
```

Three roles, same model, different **system prompts**:
- **writer** drafts and revises,
- **strict editor** critiques,
- and a **bounded loop** stops after `MAX_ROUNDS` even if it never "passes".

The critique is returned as *structured output* (`passed` + `issues`), so the
loop can branch on it mechanically rather than parsing prose.

---

## 2. Code walkthrough (block by block)

### The rubric and the critique schema
```python
MAX_ROUNDS = 3

RUBRIC = """
1. Correctness: no factual or logical errors.
2. Completeness: fully answers every part of the request.
3. Clarity: well-structured, no rambling.
4. Concision: no filler; under ~200 words unless necessary.
"""

class Critique(BaseModel):
    passed: bool
    issues: list[str]
```
- The **explicit rubric** is the design lesson — four named, checkable criteria.
  Swap it for "make it good" and critique collapses into opinion.
- `Critique` forces the editor's verdict into two machine-readable fields:
  `passed` drives the loop, `issues` drive the next revision.

### Draft — the writer persona
```python
def draft(client, task: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=800,
        system="You are a skilled writer. Produce a first draft.",
        messages=[{"role": "user", "content": task}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")
```
- A plain generation call. Nothing fancy — the quality comes from the *loop
  around it*, not this single call.

### Critique — structured self-judgment
```python
def critique(client, task: str, text: str) -> Critique:
    resp = client.messages.create(
        model=MODEL, max_tokens=600,
        system=f"You are a strict editor. Judge the draft against this rubric:\n{RUBRIC}",
        messages=[{"role": "user",
                   "content": f"TASK:\n{task}\n\nDRAFT:\n{text}\n\nReturn JSON: passed + issues."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Critique.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Critique.model_validate_json(raw)
```

| Element | Why |
|---------|-----|
| `system` = "strict editor" + rubric | a different persona from the writer — separation of concerns |
| both `task` and `text` in the prompt | the editor judges the draft *against the original request*, not in a vacuum |
| `output_config.format.json_schema` | pins the reply to the `Critique` shape (the Project 4 technique) |
| `Critique.model_validate_json(raw)` | parses + validates into a typed object the loop can branch on |

### Revise — the writer, now with a to-do list
```python
def revise(client, task: str, text: str, issues: list[str]) -> str:
    joined = "\n".join(f"- {i}" for i in issues)
    resp = client.messages.create(
        model=MODEL, max_tokens=800,
        system="You are a skilled writer. Revise the draft to fix ALL listed issues.",
        messages=[{"role": "user",
                   "content": f"TASK:\n{task}\n\nDRAFT:\n{text}\n\nISSUES TO FIX:\n{joined}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")
```
- The revision is **targeted**: it receives the exact `issues` the editor raised,
  not a generic "make it better". Specific feedback → specific fixes.

### The reflection loop
```python
def reflect(client, task: str) -> str:
    text = draft(client, task)
    print("   [round 0] drafted")
    for r in range(1, MAX_ROUNDS + 1):
        c = critique(client, task, text)
        if c.passed:
            print(f"   [round {r}] critique PASSED")
            return text
        print(f"   [round {r}] critique failed; issues: {c.issues}")
        text = revise(client, task, text, c.issues)
    print("   [stopped: hit MAX_ROUNDS — returning best effort]")
    return text
```
- Draft once, then **critique → (pass? return) → revise**, repeating. The loop
  exits early the moment the editor passes.
- `MAX_ROUNDS` is the safety valve: a too-strict rubric could never pass, so the
  loop returns the best effort rather than spinning. Bounded iteration, same
  discipline as every agent loop in this tier.

---

## 3. Running it

```bash
cd project_13_reflection
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
`requirements.txt` includes `pydantic>=2.0`. Give it a writing task at `task >` —
ideally one with several explicit requirements so the rubric has something to
catch.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The number of rounds and the exact
> issues depend on the model's own judgment; this shows the loop in action.

```
Reflection agent (draft -> critique -> revise). Give it a writing task.
Try: 'Write a 120-word pitch for a note-taking app for musicians.'

task > Write a 120-word pitch for a note-taking app for musicians.

   [round 0] drafted
   [round 1] critique failed; issues: ['Exceeds 120 words', 'Does not name a concrete feature for musicians']
   [round 2] critique PASSED

FINAL >
Scorebook is the notebook built for how musicians actually think. Capture a
riff by humming into your phone, tag it by key and tempo, and pin lyrics beside
the chords — all in one place. Search across every idea you've ever logged, sync
to your bandmates, and export clean charts for rehearsal. Stop losing 2 a.m.
melodies to voice-memo chaos. Scorebook keeps the idea and its context together,
so the next time inspiration strikes, you build on it instead of starting over.

task > quit
```

### What to notice
- **Round 0** drafts; **round 1** fails with concrete, rubric-anchored issues
  ("exceeds 120 words", "no concrete feature") — not vague grumbling. That
  specificity comes straight from the rubric.
- **Round 2** passes, so the loop returns early — it did *not* burn all
  `MAX_ROUNDS`.
- If you tightened the rubric so nothing could satisfy it, you'd instead see
  `[stopped: hit MAX_ROUNDS — returning best effort]`.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ValidationError` parsing the critique | model returned prose, not schema JSON | keep `output_config` set; ensure the SDK supports `json_schema` output |
| Always passes on round 1 | rubric too loose / generic | add sharper, checkable criteria (word count, must-include points) |
| Never passes, always hits `MAX_ROUNDS` | rubric too strict or contradictory | relax it, or raise `MAX_ROUNDS` |
| Revisions don't fix the issues | issues too vague to act on | make the editor cite the specific sentence/criterion |
| Output drifts off the original task | revise prompt dropped `task` | keep `TASK:` in the revise message (it's there by design) |
| `ImportError: pydantic` | dependency missing | `pip install -r requirements.txt` |

---

## 6. Experiments (make it yours)

1. **Tighten vs. loosen the rubric.** Add "must include exactly three bullet
   points" and watch rounds increase; then delete a criterion and watch it pass
   sooner. You're tuning the quality/latency trade-off directly.
2. **Log every draft.** Print `text` at round 0 and after each revision. Compare
   draft 0 to the final against your rubric and prove the revisions *measurably*
   improve it — the README's mastery bar.
3. **Split the models.** Draft/revise with `claude-opus-5-5` but critique with
   `claude-haiku-5-5` (or vice versa). See whether a cheaper critic still catches
   the real issues — a preview of model tiering in Project 14.

## 7. Mastered when…
Revised outputs measurably beat first drafts on your rubric within a bounded
number of loops. Next: **Project 14** splits *thinking from doing* — a strong
planner model decomposes the goal, a cheaper executor model runs each step with
tools, and the planner re-plans when a step fails (your first explicit model
tiering).
