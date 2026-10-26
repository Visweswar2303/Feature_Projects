# Project 45 — Agent evaluation harness · Deep Walkthrough

> Score an agent on two axes at once — did it pick the right **tools** (trajectory)
> and did it get the right **answer** (outcome) — then exit non-zero on failure so
> CI can gate a merge on agent behaviour, not just on unit tests.

---

## 1. The mental model

A unit test asserts a function's return value. An **agent** is a loop that makes
choices — which tool to call, in what order — before it ever produces an answer.
If you only check the final string, you miss the agent that reaches the right
answer the wrong way (e.g. hallucinating "100" without ever calling the
calculator). So we grade **two things** per case:

- **Trajectory** — the set of tools it actually invoked vs. the set it *should*
  have invoked.
- **Outcome** — does the final answer contain the expected substring?

A case passes only if **both** pass. The suite tallies passes and calls
`sys.exit(0 if all_pass else 1)` — the exit code is the whole point: a CI job
that runs `python main.py` goes red the moment a prompt change breaks tool
selection.

```
  gold case  ──▶  run_agent(task)  ──▶  (answer, trajectory)
  {task, expect_tools,                      │
   expect}                                  ▼
                                   ┌─────────────────────┐
                                   │ trajectory check:    │  expect_tools ⊆ used
                                   │   right tools used?  │  AND no stray tool
                                   ├─────────────────────┤
                                   │ outcome check:       │  expect ∈ answer
                                   │   right answer?      │
                                   └─────────┬───────────┘
                                             ▼
                              PASS only if BOTH ok → tally
                                             │
                        all pass ──▶ exit 0  │  any fail ──▶ exit 1  (CI gate)
```

---

## 2. Code walkthrough (block by block)

### A safe calculator tool
```python
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}

def _calc(expr: str):
    def ev(n):
        if isinstance(n, ast.Constant): return n.value
        if isinstance(n, ast.BinOp): return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp): return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported")
    return ev(ast.parse(expr, mode="eval").body)
```
- The agent needs a real arithmetic tool to exercise. Parsing the expression into
  an AST and walking only whitelisted operators is the **safe** alternative to
  `eval()` — a tool that evaluated arbitrary strings would be a code-execution
  hole, exactly the kind of thing a guardrails project (47) warns about.

### The tool schemas
```python
TOOLS = [
    {"name": "calculator", "description": "Evaluate arithmetic.",
     "input_schema": {"type": "object", "properties": {"expression": {"type": "string"}},
                      "required": ["expression"]}},
    {"name": "to_upper", "description": "Uppercase a string.",
     "input_schema": {"type": "object", "properties": {"text": {"type": "string"}},
                      "required": ["text"]}},
]
```
- Two tools so there is a real *choice* to grade. The **description** is the lever
  the model uses to decide which tool fits — the "Try this" experiment (break a
  description) works precisely because the model stops selecting a tool it can no
  longer understand.

### The agent loop — recording the trajectory
```python
def run_agent(client, task: str) -> tuple[str, list[str]]:
    messages = [{"role": "user", "content": task}]
    trajectory: list[str] = []
    for _ in range(6):
        resp = client.messages.create(model=MODEL, max_tokens=500, tools=TOOLS,
                                       messages=messages)
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text"), trajectory
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                trajectory.append(b.name)
                ...
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
        messages.append({"role": "user", "content": results})
    return "[no answer]", trajectory
```
- This is the standard tool-use loop (Project 8's pattern), with one addition:
  **every `tool_use` block's `b.name` is appended to `trajectory`** as it happens.
  That list *is* the trajectory we grade later.
- `stop_reason != "tool_use"` means the model is done calling tools and has
  produced the final text answer — we return both the answer and the ordered tool
  list. The `for _ in range(6)` cap stops a runaway loop. `tool_use_id` must echo
  `b.id` so the model knows which call each result answers.

### The gold eval set
```python
EVAL = [
    {"task": "What is 25 * 4?",            "expect_tools": {"calculator"}, "expect": "100"},
    {"task": "Uppercase the word 'hello'.", "expect_tools": {"to_upper"},  "expect": "HELLO"},
    {"task": "What is (12 + 8) / 5?",       "expect_tools": {"calculator"}, "expect": "4"},
    {"task": "What is the capital of France?", "expect_tools": set(),       "expect": "Paris"},
]
```
- Each row is a labelled example: the input, the **set** of tools it should use,
  and a substring the answer must contain. The last case is deliberate — the
  expected tool set is **empty**, so the agent must answer from its own knowledge
  and *not* reach for a tool it doesn't need.

### The scorer — trajectory vs. outcome
```python
for case in EVAL:
    answer, traj = run_agent(client, case["task"])
    used = set(traj)
    # Trajectory: expected tools were used, and no stray tool when none expected.
    traj_ok = case["expect_tools"].issubset(used) and (
        case["expect_tools"] or not used)
    outcome_ok = case["expect"].lower() in answer.lower()
    ok = traj_ok and outcome_ok
    passed += ok
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {case['task']}")
    print(f"        tools={traj} (expected {case['expect_tools'] or 'none'}) "
          f"traj_ok={traj_ok} outcome_ok={outcome_ok}")
```
- `traj_ok` has two halves. `expect_tools.issubset(used)` demands the required
  tools were called. The second half, `case["expect_tools"] or not used`, is the
  **no-stray-tool** rule: when `expect_tools` is empty (falsy), it collapses to
  `not used` — the agent must have called *nothing*. This is how the France case
  catches an agent that needlessly fires a tool.
- `outcome_ok` is a case-insensitive substring check — lenient on wording, strict
  on the fact. A case passes only when `traj_ok and outcome_ok`; printing both
  flags separately tells you *which axis* regressed.

### The CI gate — non-zero exit
```python
print(f"\n{passed}/{len(EVAL)} cases passed.")
# Non-zero exit on failure so CI can gate on it.
sys.exit(0 if passed == len(EVAL) else 1)
```
- **This is the load-bearing line.** A script that printed "2/4 failed" but exited
  `0` would let a broken agent sail through CI green. `sys.exit(1)` on any failure
  makes the harness behave like a test runner: your pipeline's `python main.py`
  step fails the build.

---

## 3. Running it

```bash
cd project_45_agent_eval
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py        # prints PASS/FAIL per case; exits 0 if ALL pass, 1 otherwise

# In CI this is the whole gate — the step fails when the exit code is non-zero:
python main.py && echo "agent OK" || echo "agent regressed"
echo "exit code: $?"   # 0 = all green, 1 = at least one case failed
```

---

## 4. Expected output (illustrative)

> Illustrative only — generated by hand to show the *shape*. No live run was made
> (no API key here). Exact tool lists and wording vary per run.

```
Agent eval suite (trajectory + outcome)

[PASS] What is 25 * 4?
        tools=['calculator'] (expected {'calculator'}) traj_ok=True outcome_ok=True
[PASS] Uppercase the word 'hello'.
        tools=['to_upper'] (expected {'to_upper'}) traj_ok=True outcome_ok=True
[PASS] What is (12 + 8) / 5?
        tools=['calculator'] (expected {'calculator'}) traj_ok=True outcome_ok=True
[PASS] What is the capital of France?
        tools=[] (expected none) traj_ok=True outcome_ok=True

4/4 cases passed.
```

A regression (say someone weakened the `calculator` description so the model
answers arithmetic from memory) looks like this — note the exit code:

```
[FAIL] What is 25 * 4?
        tools=[] (expected {'calculator'}) traj_ok=False outcome_ok=True
...
3/4 cases passed.
# process exits 1  → CI job goes red
```

### What to notice
- The FAIL above has `outcome_ok=True` but `traj_ok=False`: the answer was "100",
  but it *never called the calculator*. Outcome-only testing would have missed
  this — the two-axis score is what catches it.
- The France case shows `tools=[]` passing: grading an *empty* expected set is how
  you test restraint, not just capability.
- The final line is a count; the real signal is the **exit code**, which you
  never see printed — CI reads it.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use a `.env` |
| Every case FAILs on trajectory, `tools=[]` | tool descriptions too vague to select | sharpen each tool `description` |
| A case passes outcome but fails trajectory | agent reached the answer the wrong way | that's the harness working — fix the agent, not the test |
| France case FAILs with `tools=['calculator']` | stray tool call on a no-tool task | tighten the system/tool wording so it answers simple facts directly |
| Suite "passes" in CI while a case failed | you ran it in a shell that ignored the exit code | ensure CI checks `$?` / fails on non-zero — don't wrap in `|| true` |
| `calculator` returns `ERROR: unsupported` | expression used an operator not in `_OPS` | add it to the whitelist, or keep eval tasks within +−×÷^ |

---

## 6. Experiments (make it yours)

1. **Add an order check.** Trajectory today is a *set* test. Add a case needing
   two tools and assert the *ordered* list (`traj == ["calculator", "to_upper"]`)
   so you can catch wrong-order agents, not just wrong-tool ones.
2. **Add a regression you expect to fail.** Blank out the `calculator`
   description, re-run, and confirm the arithmetic cases flip to
   `traj_ok=False` while the France case stays green — proving the suite isolates
   the break.
3. **Emit JUnit XML.** Have `main` write a `results.xml` in JUnit format so a CI
   dashboard renders each case as a named test with its two sub-assertions.

## 7. Mastered when…
A change that breaks tool selection fails your suite **automatically** — the CI
job goes red on the exit code, and the FAIL line tells you whether the trajectory
or the outcome regressed. You now treat agents like services with a test gate,
not like prompts you eyeball. Next: **Project 46** instruments every call so you
can answer "what did this run cost, and what was its p95 latency?"
