# Project 8 — Your First Tool Call (Manual Loop) · Deep Walkthrough

> The atom of every agent. Give the model ONE tool (a safe calculator) and handle
> the tool-use handshake **by hand**. Doing this manually once is the single best
> preparation for Tier 2, where frameworks automate exactly this loop.

---

## 1. The mental model

A model can't run code — but it can **ask you** to. You advertise tools; when the
model wants one, it stops and emits a `tool_use` block instead of a final answer.
You run the tool, hand the result back, and call again. It's a **handshake over
multiple API calls**, not one call:

```
   you: question + tools=[calculator]
        │
        ▼
   model ──▶ stop_reason == "tool_use"   (block: calculator(expression="..."))
        │                                   └─ you run safe_calc, get result
        ▼
   you: tool_result (tool_use_id MUST match) ──▶ call again
        │
        ▼
   model ──▶ stop_reason == "end_turn"   (final text answer)   ✓

   loop, bounded by MAX_ITERS (the model may want tools more than once)
```

Why a **loop** and not a single round-trip: one question may need several tool
calls, and the model only asks for the next one after seeing the previous result.

---

## 2. Code walkthrough (block by block)

### Config
```python
MODEL = "claude-opus-5-5"
MAX_ITERS = 5  # guard against runaway loops
```
- `MAX_ITERS` caps how many times the handshake can repeat, so a confused model
  can't request tools forever. The loop returns a clear "stopped" message instead.

### The tool definition — what the model sees
```python
CALCULATOR_TOOL = {
    "name": "calculator",
    "description": (
        "Evaluate a basic arithmetic expression (+, -, *, /, parentheses, "
        "exponent **). Use this for ANY math instead of computing it yourself."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "expression": {"type": "string", "description": "e.g. '3 * (4 + 5)' or '2 ** 10'"}
        },
        "required": ["expression"],
    },
}
```

| Field | What it does |
|-------|--------------|
| `name` | the identifier the model uses when requesting the tool |
| `description` | **the most important field** — tells the model *when* to call it; "Use this for ANY math instead of computing it yourself" is what makes the model delegate |
| `input_schema` | a JSON Schema for the arguments; the model must produce an `expression` string |
| `required` | fields the model must supply |

- A weak `description` is the usual reason a model stops calling a tool correctly
  — it's the contract, not a comment.

### The safe evaluator — never `eval()`
```python
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
    ast.Mod: operator.mod,
}

def safe_calc(expression: str) -> float:
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp):
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp):
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError("unsupported expression")
    return ev(ast.parse(expression, mode="eval").body)
```
- The expression text comes from the **model** — treat it as untrusted. `eval()`
  would execute arbitrary Python (imports, file access, anything). Instead this
  **parses the AST** and walks only nodes on an allow-list: numeric constants,
  the arithmetic binary ops in `_OPS`, and unary minus. Anything else (a function
  call, a name, an attribute) hits `raise ValueError("unsupported expression")`.
  This is the security lesson: **a tool that runs model-provided input must be
  sandboxed.**

### Dispatch — errors as data
```python
def run_tool(name, tool_input) -> str:
    if name == "calculator":
        try:
            return str(safe_calc(tool_input["expression"]))
        except Exception as e:
            return f"ERROR: {e}"
    return f"ERROR: unknown tool '{name}'"
```
- On failure it returns `"ERROR: ..."` **as the tool result** rather than raising.
  Handing the error back **as data** lets the model see what went wrong and
  recover (retry with a corrected expression) — the same self-correction idea as
  Project 4's retry loop.

### The manual loop — the heart of the project
```python
def answer_with_tools(client, question) -> str:
    messages = [{"role": "user", "content": question}]

    for _ in range(MAX_ITERS):
        response = client.messages.create(
            model=MODEL, max_tokens=1024,
            tools=[CALCULATOR_TOOL],
            messages=messages,
        )

        # Always append the assistant turn (it contains any tool_use blocks).
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")
```
- `tools=[CALCULATOR_TOOL]` advertises the tool on every call.
- The assistant turn is appended **as `response.content`** (the raw block list),
  because it may contain `tool_use` blocks the next call must reference — you
  can't flatten it to a string here.
- `stop_reason != "tool_use"` means the model is done and gave a final text
  answer — return it. (`"tool_use"` is the new stop reason this project
  introduces, alongside `end_turn`/`max_tokens` from Project 1.)

### Running the requested tools
```python
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"   [tool_use] {block.name}({block.input})")
                result = run_tool(block.name, block.input)
                print(f"   [result ] {result}")
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,   # MUST match the tool_use id
                        "content": result,
                    }
                )

        messages.append({"role": "user", "content": tool_results})

    return "[stopped: hit MAX_ITERS without a final answer]"
```
- Iterate the content blocks; for **each** `tool_use` block, run the tool and
  build a `tool_result` block. `tool_use_id` **must equal** the originating
  block's `id` — that's how the model pairs a result with the request it made
  (there can be several in one turn).
- All results go back in a **single `user` message**, then the loop calls again so
  the model can use them. If `MAX_ITERS` is exhausted with no final answer, it
  returns the explicit stopped message instead of hanging.

### The REPL
```python
    print("Calculator agent (manual tool loop). Ask a math question, or 'quit'.")
    print("Try: 'What is 17% of 240, plus 36?'\n")
    ...
    print(f"\nclaude > {answer_with_tools(client, q)}\n")
```
- Interactive loop; the `[tool_use]`/`[result]` prints let you watch the handshake
  happen live. `quit`/`exit`/`q` and Ctrl-C/Ctrl-D exit cleanly.

---

## 3. Running it

```bash
cd project_08_first_tool
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

Ask a math question at the `you >` prompt and watch the `[tool_use]` / `[result]`
trace between your question and the final answer.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. The `[tool_use]`/`[result]` lines are
> printed by the loop as the handshake unfolds.

```
Calculator agent (manual tool loop). Ask a math question, or 'quit'.
Try: 'What is 17% of 240, plus 36?'

you > What is 17% of 240, plus 36?

   [tool_use] calculator({'expression': '0.17 * 240 + 36'})
   [result ] 76.8

claude > 17% of 240 is 40.8, and adding 36 gives 76.8.

you > Take 2 to the 10th power, then divide that by 8.

   [tool_use] calculator({'expression': '2 ** 10'})
   [result ] 1024
   [tool_use] calculator({'expression': '1024 / 8'})
   [result ] 128.0

claude > 2 to the 10th power is 1024, and dividing by 8 gives 128.

you > quit
bye
```

### What to notice
- Between your question and the answer, the model **stopped to ask for the tool**
  (`stop_reason == "tool_use"`), you ran it, and it resumed — one full handshake.
- The second question drove the **loop twice**: the model asked for `2 ** 10`,
  saw `1024`, *then* asked to divide it by 8. That's why it must be a loop.
- The model delegated the arithmetic instead of computing it itself — because the
  tool `description` told it to. Weaken that description and it stops doing so.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| `tool_use_id` mismatch / `BadRequestError` on the follow-up call | `tool_result.tool_use_id` didn't match the `tool_use.id` | copy `block.id` into the result (as the code does) |
| Model never calls the tool (does math itself) | weak/ambiguous tool `description` | strengthen it ("Use this for ANY math instead of computing it yourself") |
| `[stopped: hit MAX_ITERS ...]` | multi-step task needed more rounds, or a loop of errors | raise `MAX_ITERS`, or fix why the tool keeps erroring |
| Assistant turn lost its tool request | appended joined text instead of `response.content` | append the raw block list: `{"role":"assistant","content":response.content}` |
| Tool crashes the program on bad input | let an exception propagate out of `run_tool` | catch it and return `"ERROR: ..."` as the result so the model can recover |

---

## 6. Experiments (make it yours)

1. Ask "What is 17% of 240, plus 36?" and watch the single handshake, then ask a
   two-step question ("2 to the 10th, then divided by 8") and confirm the loop
   runs **twice** — the model only asks for step 2 after seeing step 1's result.
2. **Weaken the tool `description`** to just "A calculator." and re-ask a math
   question — observe the model start doing arithmetic itself (often wrong)
   instead of calling the tool. The description *is* the behaviour.
3. Give it an expression the safe evaluator rejects (ask it to compute something
   with a function like `sqrt`) — watch `run_tool` return `ERROR: unsupported
   expression` as data and the model adapt or explain, without crashing.

## 7. Mastered when…
You can **draw the tool-use handshake from memory** — advertise tools → model
stops with `tool_use` → run it → return a `tool_result` with the matching
`tool_use_id` → call again, bounded by `MAX_ITERS` — and explain why it must be a
loop. **This is exactly what `create_react_agent` / `AgentExecutor` automate in
Projects 9–10** — you'll now understand what those frameworks hide.
