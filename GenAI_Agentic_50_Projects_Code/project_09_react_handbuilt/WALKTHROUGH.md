# Project 9 — Hand-built ReAct Agent · Deep Walkthrough

> Several tools, the model chooses and chains them, and *you* own the loop. This
> is the reference implementation of an agent — no framework hiding anything.
> Every framework in the course gets diffed against this file.

---

## 1. The mental model

An **agent** is a loop around the one call from Project 8. The model doesn't do
tools for you — it only *requests* them. You run the tool, feed the result back,
and call again. Repeat until the model stops asking.

```
   task ─▶ messages[] ─▶ create(tools=…)
                             │
             stop_reason == "tool_use"?
             ┌──────── yes ──────────┐          no ──▶ final text
             ▼                        │
   run EVERY tool_use block      append results
   (calculator / time / file)    as one user turn
             └──────────▲───────────┘   (loop, capped by MAX_ITERS)
```

Three ideas this project burns in:
1. The model picks the tool; you never hard-code "if task mentions math, calc".
2. One assistant turn can contain **several** `tool_use` blocks — run them all.
3. The loop needs a **hard cap** (`MAX_ITERS`) or a confused model runs forever.

---

## 2. Code walkthrough (block by block)

### Config & the safety boundary
```python
MODEL = "claude-opus-5-5"
MAX_ITERS = 8

SCRATCH = Path(__file__).parent / "scratch"
SCRATCH.mkdir(exist_ok=True)
(SCRATCH / "numbers.txt").write_text("10\n20\n30\n40\n", encoding="utf-8")
```
- `MAX_ITERS` caps the ReAct loop — a wrong tool result can send the model in
  circles, and you pay per call. Always bound an agent loop.
- The agent can read files, so it gets a **jail**: `SCRATCH`. A seed file is
  written so the demo task has something to read.

### Tool implementations
```python
def _calc(expr: str):
    def ev(n):
        if isinstance(n, ast.Constant):   return n.value
        if isinstance(n, ast.BinOp):      return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp):    return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported")
    return ev(ast.parse(expr, mode="eval").body)
```
- The calculator parses an AST and walks it with a whitelist of operators — it is
  **not** `eval()`, which would execute arbitrary Python. Never give a model
  `eval`.
```python
def tool_read_file(filename: str) -> str:
    target = (SCRATCH / filename).resolve()
    if SCRATCH.resolve() not in target.parents and target != SCRATCH.resolve():
        return "ERROR: access outside scratch directory is not allowed"
    ...
```
- `.resolve()` then a containment check blocks path-traversal (`../../etc/passwd`).
  The model's input is **untrusted** — validate every path it hands you.
- Every tool returns a **string**, and on failure returns `"ERROR: …"` as data
  rather than raising. A raised exception would kill the loop; an error string
  lets the model read it and recover.

### The tool schemas the model sees
```python
TOOLS = [
    {"name": "calculator",
     "description": "Evaluate an arithmetic expression. Use for ALL math.",
     "input_schema": {"type": "object",
         "properties": {"expression": {"type": "string"}},
         "required": ["expression"]}},
    {"name": "current_time",
     "description": "Get the current local date and time. Takes no input.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "read_file", ...},
]
```

| Field | Role |
|-------|------|
| `name` | the identifier the model emits in a `tool_use` block |
| `description` | the *only* thing the model uses to decide **when** to call — write it like an API doc |
| `input_schema` | JSON Schema; the model fills it, and it shapes `block.input` |
| `required` | fields the model must supply (`current_time` needs none) |

### The dispatch table
```python
DISPATCH = {
    "calculator":  lambda i: tool_calculator(i["expression"]),
    "current_time": lambda i: tool_current_time(),
    "read_file":   lambda i: tool_read_file(i["filename"]),
}
```
- Maps a tool name to the Python that runs it, unpacking `block.input`. Keeping
  the *schema* (what the model sees) separate from *dispatch* (what you run) is
  the clean pattern you'll keep for the rest of the course.

### The ReAct loop — the heart of the project
```python
def run_agent(client, task: str) -> str:
    messages = [{"role": "user", "content": task}]
    for step in range(1, MAX_ITERS + 1):
        resp = client.messages.create(
            model=MODEL, max_tokens=1024, tools=TOOLS, messages=messages
        )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        results = []
        for block in resp.content:
            if block.type == "tool_use":
                print(f"   step {step}: {block.name}({block.input})")
                out = DISPATCH[block.name](block.input)
                results.append({"type": "tool_result",
                                "tool_use_id": block.id, "content": out})
        messages.append({"role": "user", "content": results})
    return "[stopped: hit MAX_ITERS]"
```
- `messages.append({"role": "assistant", "content": resp.content})` — push the
  **raw** content back, blocks and all. The `tool_use` blocks must survive in the
  history or the next call has no idea what it asked for.
- `if resp.stop_reason != "tool_use"` is the exit: the model answered in text.
- The **inner `for`** runs *every* `tool_use` block in the turn — a frequent
  beginner bug is handling only the first.
- Each result is a `tool_result` block carrying the matching `tool_use_id`. That
  id is how the model pairs a result with its request — mismatch it and you get
  an API error.
- All results go back as **one** `user` turn, preserving the alternation
  user → assistant → user.

---

## 3. Running it

```bash
cd project_09_react_handbuilt
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
It is a REPL — type a task at `task >`, or `quit` to exit. The suggested task
exercises all three tools.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Wording, token counts, and the
> timestamp will differ, but the *shape* of the trace is what matters.

```
Hand-built ReAct agent with 3 tools. Example task below; or type your own.

Try: 'Read numbers.txt, sum the numbers, and tell me the current time.'

task > Read numbers.txt, sum the numbers, and tell me the current time.

   step 1: read_file({'filename': 'numbers.txt'})
           -> '10\n20\n30\n40\n'
   step 2: calculator({'expression': '10+20+30+40'})
           -> '100'
   step 3: current_time({})
           -> '2026-10-26 14:03:51'

claude > The numbers in numbers.txt sum to 100. The current time is
2026-10-26 14:03:51.

task > quit
```

### What to notice
- Three iterations, one tool each: the model **chained** `read_file` →
  `calculator` → `current_time`, feeding each result into the next decision.
- It never did the arithmetic itself — the system nudges it toward the tool, and
  tools are reliable where token-by-token mental math is not.
- The final turn has `stop_reason == "end_turn"` (text, no tool), which is what
  breaks the loop and returns the answer.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `KeyError` in `DISPATCH[block.name]` | model called a tool name not in the table | keep `TOOLS` names and `DISPATCH` keys identical |
| `[stopped: hit MAX_ITERS]` | model looped without converging | tighten tool descriptions, or raise `MAX_ITERS` |
| `ERROR: no such file 'numbers.txt' in scratch` | scratch seed missing / wrong filename | let the script recreate `scratch/`, or re-run from the project dir |
| `ERROR: access outside scratch directory` | model passed a path with `..` or absolute | expected — the jail is working; refine the task |
| API 400 about `tool_use` / `tool_result` ids | result turn missing or id mismatch | append results as one `user` turn with the exact `tool_use_id` |
| `calculator` returns `ERROR: unsupported` | expression used a non-whitelisted node (e.g. a function call) | keep it arithmetic, or extend `_OPS` |

---

## 6. Experiments (make it yours)

1. **Add a fourth tool** — `word_count(filename)` that counts words in a scratch
   file. Add the schema, the dispatch entry, and the implementation; confirm the
   model picks it unprompted when you ask "how many words in todo.txt?".
2. **Sabotage a description** — change `calculator`'s description to just `"math"`
   and watch the model start doing arithmetic itself or mis-routing. Restore it
   and see tool selection sharpen. Descriptions *are* the control surface.
3. **Print the trajectory length** — after the loop, print `len(messages)` and
   `step`. Give it a 1-tool task vs. the 3-tool task and compare how the message
   list grows.

## 7. Mastered when…
Your agent solves a 3-tool task unaided and you can trace every decision — which
tool, why, and how each result fed the next call. Keep this file: **Project 10**
rebuilds exactly this agent in LangChain so you can point at each framework piece
and name which line of your hand-written loop it replaced.
