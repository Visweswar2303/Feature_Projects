# Project 10 — The Same Agent in LangChain · Deep Walkthrough

> Rebuild Project 9's three-tool agent with LangChain's tool-calling agent, then
> diff the traces. The point isn't LangChain — it's seeing *exactly* which lines
> of your hand-written loop the framework automates, and which rules survive.

---

## 1. The mental model

LangChain doesn't change the ReAct loop — it **hides** it. The
`while stop_reason == "tool_use"` loop you wrote in Project 9 now lives inside
`AgentExecutor`. You supply the same three ingredients; the executor turns the
crank.

```
   Project 9 (you own it)          Project 10 (framework owns it)
   ───────────────────────         ──────────────────────────────
   TOOLS = [ {schema}, … ]    ──▶   @tool  (docstring = description)
   while loop + dispatch      ──▶   AgentExecutor(agent, tools)
   messages.append(...)       ──▶   {agent_scratchpad} placeholder
   print(step …)              ──▶   verbose=True trace
```

The rule that did **not** change: the tool's natural-language description is what
the model uses to choose. In Project 9 it was the schema `description`; here it's
the **docstring**. Weak docstring → bad tool choice, same as before.

---

## 2. Code walkthrough (block by block)

### Imports — the LangChain surface
```python
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
```
- `ChatAnthropic` is the model wrapper (replaces `anthropic.Anthropic()`).
- `tool` is the decorator that builds a tool from a function + docstring.
- `create_tool_calling_agent` wires model + tools + prompt; `AgentExecutor` runs
  the loop.

### Tools via the `@tool` decorator
```python
@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression. Use for ALL math."""
    try:
        return str(_calc(expression))
    except Exception as e:
        return f"ERROR: {e}"
```
- The **docstring becomes the description** the model sees, and the type-hinted
  signature (`expression: str`) becomes the `input_schema`. Compare to Project 9,
  where you wrote that JSON by hand — same information, less boilerplate.
- The calculator body (`_calc`, AST walk) and the scratch-dir jail in `read_file`
  are copied verbatim from Project 9. The *safety logic is yours*; the framework
  only handles plumbing.

| Project 9 | Project 10 equivalent |
|-----------|----------------------|
| `"name": "calculator"` | the function name `calculator` |
| `"description": "…"` | the docstring |
| `"input_schema": {…}` | the typed signature |
| manual `DISPATCH` lambda | the decorated function itself |

### Assembling the agent
```python
def build_agent() -> AgentExecutor:
    llm = ChatAnthropic(model=MODEL, max_tokens=1024)
    tools = [calculator, current_time, read_file]

    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant. Use tools when they help."),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])

    agent = create_tool_calling_agent(llm, tools, prompt)
    return AgentExecutor(agent=agent, tools=tools, verbose=True)
```
- `{input}` is your task; `{agent_scratchpad}` is **where the tool-call loop state
  lives** — it is the framework's version of the growing `messages` list you
  appended to by hand. Omit that placeholder and the agent can't see its own
  prior tool calls.
- `create_tool_calling_agent` binds the tool schemas to the model. `AgentExecutor`
  is the loop: call model → if tool requested, run it → append result → repeat.
- `verbose=True` prints the trace. This is the direct analog of your
  `print(f"   step {step}: …")` lines — read it side by side with your Project 9
  logs.

### Running a task
```python
result = executor.invoke({"input": task})
print(f"\nFINAL > {result['output']}\n")
```
- `invoke` runs the whole loop and returns a dict; the answer is under
  `"output"`. There is no `stop_reason` to check and no `messages` to maintain —
  the executor did all of that for you.

---

## 3. Running it

```bash
cd project_10_langchain_agent
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
`requirements.txt` adds `langchain`, `langchain-anthropic`, and `langchain-core`
on top of the SDK. Run the **same** task as Project 9 so you can diff the traces.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. LangChain's `verbose` formatting and
> exact text vary by version; the structure is the takeaway.

```
LangChain tool-calling agent. Try the same task as Project 9.

Try: 'Read numbers.txt, sum the numbers, and tell me the current time.'

task > Read numbers.txt, sum the numbers, and tell me the current time.


> Entering new AgentExecutor chain...

Invoking: `read_file` with `{'filename': 'numbers.txt'}`
10
20
30
40

Invoking: `calculator` with `{'expression': '10+20+30+40'}`
100

Invoking: `current_time` with `{}`
2026-10-26 14:07:12

The file sums to 100, and the current time is 2026-10-26 14:07:12.

> Finished chain.

FINAL > The file sums to 100, and the current time is 2026-10-26 14:07:12.

task > quit
```

### What to notice
- The **same three tool calls in the same order** as Project 9. The model's
  reasoning didn't change — only who runs the loop did.
- `Invoking: <tool> with <input>` is LangChain's rendering of exactly what your
  `step N: tool(input)` prints showed. Map them one-to-one.
- `> Entering/Finished chain` brackets the loop that was your `for step in
  range(MAX_ITERS)`. The executor has its own iteration limit under the hood.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ImportError` on `langchain.agents` | LangChain not installed / too old | `pip install -r requirements.txt` (needs `langchain>=0.3`) |
| `KeyError: 'agent_scratchpad'` | prompt missing the `placeholder` line | keep the `("placeholder", "{agent_scratchpad}")` entry |
| Agent never calls a tool | docstring too vague for the model to match | strengthen the docstring (it *is* the description) |
| `result['output']` raises `KeyError` | read a different key | the answer is under `"output"` |
| Tool selection degrades vs. Project 9 | docstring weakened or dropped | restore a precise, imperative docstring |
| Auth error inside `ChatAnthropic` | key not in env | export `ANTHROPIC_API_KEY` before running |

---

## 6. Experiments (make it yours)

1. **Diff the traces.** Run the identical task here and in Project 9. Line up
   LangChain's `Invoking:` lines against your `step N:` prints and confirm the
   tool sequence matches.
2. **Break a docstring.** Change `calculator`'s docstring to `"math stuff"` and
   watch tool choice get shakier — proving the docstring is the same control
   surface as the Project 9 schema description.
3. **Add a tool with no docstring.** Define `@tool def ping(): return "pong"` with
   an empty body/docstring and observe LangChain complain or the model ignore it —
   the framework *requires* the description you might be tempted to skip.

## 7. Mastered when…
You can point at each LangChain piece — `@tool`, the `{agent_scratchpad}`
placeholder, `create_tool_calling_agent`, `AgentExecutor`, `verbose` — and say
which line of your hand-built Project 9 loop it replaced. Next: **Project 11**
gives the agent real reach with Claude's server-side `web_search` / `web_fetch`
tools, shifting the lesson from loop-mechanics to tool *design* and grounding.
