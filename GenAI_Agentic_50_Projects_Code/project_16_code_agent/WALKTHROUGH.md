# Project 16 — Code-Execution Agent (Sandboxed) · Deep Walkthrough

> The agent **writes Python, runs it, reads the output, and iterates** to answer
> data questions. Running model-written code is powerful and dangerous, so it runs
> in Claude's **server-side sandbox** — never in your process. That's the safe
> default.

---

## 1. The mental model

Some questions can't be answered by reasoning in tokens — they need *computation*
(statistics, parsing, simulation). A code agent closes the loop: generate code →
execute → observe stdout/stderr → fix and retry → answer.

```
   question
      │
   ┌──▼───────────────────────────────┐
   │ model WRITES python               │
   └──┬───────────────────────────────┘
      │ code_execution (SERVER-SIDE)
   ┌──▼───────────────────────────────┐
   │ ANTHROPIC's sandbox runs it,      │   ← not your machine, not your process
   │ returns stdout / stderr           │
   └──┬───────────────────────────────┘
      │ errored? model reads it and rewrites ──┐
      └── clean final answer ◀─────────────────┘
```

The safety lesson is the whole point: **model-generated code is untrusted.**
Here it runs in a managed sandbox. If you ever run such code locally, you need an
isolated container, no network, resource caps, and a throwaway filesystem (see the
README's safety note).

---

## 2. Code walkthrough (block by block)

### The server-side code tool and its beta flag
```python
MODEL = "claude-opus-5-5"

CODE_TOOL = [{"type": "code_execution_20260521", "name": "code_execution"}]
CODE_BETA = ["code-execution-2025-08-25"]

SYSTEM = (
    "You are a data analyst. When a question needs computation or data wrangling, "
    "WRITE AND RUN Python with the code_execution tool rather than guessing. "
    "If your code errors, read the error and fix it. Give a clear final answer."
)
```

| Item | Meaning |
|------|---------|
| `CODE_TOOL` | a **server-side** tool (defined by `type`, no `input_schema`) — Anthropic runs the code |
| `code_execution_20260521` | the versioned tool identifier, pinning behaviour |
| `CODE_BETA` | the beta header value this tool requires — passed via `betas=` |
| `SYSTEM` | tells the model to *compute, not guess*, and to **debug its own errors** |

- The system prompt is doing real work: "rather than guessing" pushes the model to
  execute instead of hand-waving a numeric answer, and "if your code errors, read
  the error and fix it" authorizes the iterate-on-failure behaviour.

### The analyze loop
```python
def analyze(client, question: str) -> str:
    messages = [{"role": "user", "content": question}]
    while True:
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=2048, betas=CODE_BETA,
            system=SYSTEM, tools=CODE_TOOL, messages=messages,
        )
        for block in resp.content:
            if block.type == "server_tool_use" and block.name == "code_execution":
                code = block.input.get("code", "")
                print("   [running code]\n" + "\n".join("     " + ln for ln in code.splitlines()))

        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "pause_turn":
            continue
        return "".join(b.text for b in resp.content if b.type == "text")
```
- `client.beta.messages.create(..., betas=CODE_BETA)` — note the **`beta`**
  namespace and the `betas=` argument. Code execution is a beta feature, so it
  can't go through the plain `messages.create`.
- Like the web agent (Project 11), this is a **server-side** tool: you don't build
  `tool_result` blocks, and there's no dispatch. The sandbox runs the code and the
  results come back inline.
- The `server_tool_use` block carries the model's `code` in `block.input["code"]`
  — printed here purely for **visibility** so you can watch what it ran.
- `stop_reason == "pause_turn"` resumes long runs via `while True` + `continue`;
  any other stop returns the final text.

---

## 3. Running it

```bash
cd project_16_code_agent
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
Only `anthropic` + `python-dotenv` are required locally — **no Python data
libraries on your machine**, because the code runs in Anthropic's sandbox. Your
key/account must have the code-execution beta enabled. Ask a compute question at
`you >`.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The generated code and the exact
> numbers (random sampling!) will differ each time; this shows the write-run-answer
> flow.

```
Sandboxed code-execution analyst. Ask a data/compute question, or 'quit'.
Try: 'Generate 1000 samples from a normal dist (mean 5, sd 2) and give the mean,
median, and 95th percentile.'

you > Generate 1000 samples from a normal dist (mean 5, sd 2) and give the mean, median, and 95th percentile.

   [running code]
     import numpy as np
     rng = np.random.default_rng(0)
     x = rng.normal(5, 2, 1000)
     print(float(x.mean()), float(np.median(x)), float(np.percentile(x, 95)))

claude > Across 1000 samples drawn from a Normal(mean=5, sd=2) distribution:
- Mean: ~5.01
- Median: ~5.00
- 95th percentile: ~8.3
These match expectations: the mean and median sit near 5, and the 95th percentile
is roughly mean + 1.645 x sd.

you > quit
```

### What to notice
- The `[running code]` block is the model's **actual Python**, executed in the
  sandbox — your machine never imported numpy.
- The model didn't *guess* the statistics; it computed them, then explained why
  they line up with theory (95th percentile ≈ mean + 1.645·sd).
- If the first attempt had thrown (say a typo), you'd see a second `[running code]`
  block where it fixed the error — the self-debugging loop the system prompt asks
  for.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| 400 about unknown beta / tool type | account lacks the code-execution beta, or SDK too old | enable the beta for your key; upgrade `anthropic` |
| `AttributeError: beta` | SDK version predates `client.beta.messages` | upgrade `anthropic>=0.40` |
| No `[running code]` printed | model answered without executing | strengthen `SYSTEM` ("WRITE AND RUN… rather than guessing") or ask a clearly computational question |
| Loop stuck resuming | partial assistant content not appended before retry | append `resp.content` each iteration, then `continue` (as written) |
| Answer truncated | `max_tokens=2048` hit on a long result | raise `max_tokens` |
| Tempted to run the code locally | misreading the design | don't — the sandbox is deliberate; see the README safety note |

---

## 6. Experiments (make it yours)

1. **Trigger self-debugging.** Ask for something that invites an easy bug (e.g.
   "read this CSV string and average column B" with a messy header). Watch for a
   second `[running code]` block where it fixes its own error — the mastery
   behaviour.
2. **Paste real data.** Give it a small CSV inline and ask for the top-3 rows by a
   column. Confirm it parses and computes rather than eyeballing.
3. **Articulate the safety boundary.** Write down, in your own words, why the same
   loop with a local `exec()` would be dangerous and what four controls the README
   lists (container, no network, resource caps, scratch-only FS). This is half the
   project's point.

## 7. Mastered when…
The agent solves a data task by writing, running, and **fixing its own code**, and
you can articulate why local execution of model code demands a sandbox. Next:
**Project 17** stops hand-wrapping tools entirely — it connects the agent to a
standardized **MCP server** and discovers its tools at runtime.
