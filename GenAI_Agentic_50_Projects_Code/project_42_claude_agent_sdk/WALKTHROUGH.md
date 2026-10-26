# Project 42 — Claude Agent SDK: a production-shaped agent · Deep Walkthrough

> Build an agent on the **Claude Agent SDK** — the harness behind Claude Code,
> packaged as a library. You get the agent loop, built-in tools (Read/Glob/Grep/
> Bash/Write), context management, and permission gating *for free* — things the
> API-level frameworks made you assemble by hand.

---

## 1. The mental model

Everything before this project built the agent *loop* yourself — the manual
`while stop_reason == "tool_use"` cycle, your own tool handlers, your own context
trimming. The Claude Agent SDK is the opposite altitude: **Anthropic's own agent
harness as a library.** You hand it a prompt and some options; it drives the
whole loop.

The single most important thing to internalize:

> **This is a DIFFERENT package from the `anthropic` SDK** used in every other
> project. There you called `anthropic.Anthropic().messages.create(...)` — a thin
> client over the Messages API. Here you `import` from **`claude_agent_sdk`** and
> call **`query(prompt, options)`**, which is the full Claude Code engine. They
> are not interchangeable.

```
   prompt ──▶ query(prompt, options) ──▶ async stream of messages
                      │                        ├─ assistant text
   ClaudeAgentOptions │  drives the loop:      ├─ tool_use  (Read/Glob/Grep…)
   ├─ system_prompt   │  • calls built-in      ├─ tool_result
   ├─ allowed_tools   │    tools               └─ … until done or max_turns
   ├─ permission_mode │  • manages context
   └─ max_turns       │  • gates permissions
                      ▼
          built-in tools (NOT written by you): Read, Glob, Grep, Bash, Write, …
```

And it runs on a different substrate: **the SDK drives the Claude Code CLI**, so
you need **Node.js + the Claude Code CLI on your PATH** — not just a Python
package. The Python `claude_agent_sdk` is a thin async wrapper around that engine.

---

## 2. Code walkthrough (block by block)

### Imports — note the package and the async runtime
```python
import anyio
from claude_agent_sdk import ClaudeAgentOptions, query
```
- **`claude_agent_sdk`**, not `anthropic`. `query` is the entry point;
  `ClaudeAgentOptions` configures the agent.
- **`anyio`** — `query` is an **async generator**, so the program needs an async
  event loop. `anyio.run(...)` provides it (works over asyncio or trio).

### Configuring the agent
```python
options = ClaudeAgentOptions(
    system_prompt="You are a careful coding assistant. Explain what you do.",
    allowed_tools=["Read", "Glob", "Grep"],   # no Write/Bash in this demo
    permission_mode="default",                 # prompts before risky actions
    max_turns=6,
)
```
- `system_prompt` — the agent's persona/instructions, same concept as always.
- **`allowed_tools` is the least-privilege allow-list.** The SDK ships many
  built-in tools (Read, Write, Edit, Bash, Glob, Grep, WebSearch, …); this demo
  permits only the **read-ish** three. The agent *cannot* Write or run Bash here —
  it physically lacks the capability, not just the instruction. Expand this list
  deliberately, never blanket-allow.
- **`permission_mode="default"`** prompts before risky actions. Other modes exist
  (e.g. an auto-accept-edits mode); `"default"` is the safe starting point.
- **`max_turns=6`** caps the agent loop — the SDK's built-in runaway guard,
  analogous to AutoGen's `max_consecutive_auto_reply`.

### Driving the loop and reading the stream
```python
async for message in query(prompt=prompt, options=options):
    for block in getattr(message, "content", []) or []:
        text = getattr(block, "text", None)
        if text:
            print(text, end="", flush=True)
print()
```
- **`query(...)` returns an async iterator.** You `async for` over it; each
  `message` is one step the agent emitted — assistant text, a tool call, a tool
  result. The SDK has already *executed* the tools and managed context between
  steps; you're just observing the stream.
- `getattr(message, "content", []) or []` defensively handles messages with no
  `content` (e.g. a result-only event). Likewise `getattr(block, "text", None)`
  prints only text blocks and skips tool-use / tool-result blocks — the same
  "content is a list of typed blocks" discipline from Project 1, applied to the
  SDK's richer message types.
- `end="", flush=True` streams output as it arrives, so you watch the agent work
  live rather than waiting for a final dump.

### Entry point
```python
def main() -> None:
    print("Claude Agent SDK demo (read-only tools). Example task below.")
    print("Task: 'List the Python files in this folder and summarize what main.py does.'\n")
    anyio.run(run,
              "List the Python files in the current folder and summarize what main.py does.")
```
- **`anyio.run(run, "...")`** bridges the sync `main()` into the async `run()`,
  passing the hard-coded task as `run`'s `prompt` argument. No CLI args here.
- The task is chosen to exercise exactly the allowed tools: **Glob** (list `.py`
  files) + **Read** (open `main.py`) — and nothing that needs Write or Bash.

---

## 3. Running it

```bash
cd project_42_claude_agent_sdk

# 1. Node.js + the Claude Code CLI must be on your PATH — the SDK DRIVES the CLI.
node --version          # confirm Node is installed
claude --version        # confirm the Claude Code CLI is installed & on PATH

# 2. Python deps (the claude-agent-sdk package — NOT the anthropic package)
pip install -r requirements.txt     # claude-agent-sdk, anyio, python-dotenv

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py          # no CLI args — the task is hard-coded
```

Docs: `code.claude.com/docs/en/agent-sdk`

> **The Node.js + CLI prerequisite is not optional.** Unlike every other project
> (pure-Python `anthropic`/framework packages), the Claude Agent SDK is a wrapper
> that *launches* the Claude Code engine. If `claude` isn't on PATH, `query()`
> fails to start the subprocess no matter how correct your Python is.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key, and no Node/CLI in this environment).
> Illustrative only — the agent's wording and exact tool order vary per run.

```
Claude Agent SDK demo (read-only tools). Example task below.
Task: 'List the Python files in this folder and summarize what main.py does.'

I'll start by finding the Python files in this folder.
[uses Glob: **/*.py  →  main.py]

Found one Python file: main.py. Let me read it.
[uses Read: main.py]

Summary: main.py is a small demo of the Claude Agent SDK. It builds a
ClaudeAgentOptions with read-only tools (Read, Glob, Grep), permission_mode
"default", and max_turns=6, then runs query() over an async loop and prints the
streamed text. It does not write files or run shell commands.
```

### What to notice
- The agent **chose and ran the tools itself** (`Glob` then `Read`) — you never
  wrote a tool handler or a loop. That's the harness doing the work the frameworks
  in Projects 37–41 made you orchestrate.
- It **stayed within the allow-list.** It never attempted Write or Bash, because
  those tools weren't granted — least privilege enforced by configuration.
- Text streams incrementally (`flush=True`); tool-use/tool-result blocks are
  skipped by the `if text:` filter, so you see prose, not raw tool JSON.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `claude: command not found` / SDK fails to spawn a subprocess | Claude Code CLI not installed or not on PATH | install the Claude Code CLI and ensure `claude --version` works in the same shell |
| `ModuleNotFoundError: No module named 'claude_agent_sdk'` | installed `anthropic` instead of the agent SDK | `pip install -r requirements.txt` — this project needs **`claude-agent-sdk`**, a different package |
| `RuntimeError: no running event loop` / coroutine never awaited | called `query()` without an async runtime | drive it with `anyio.run(run, prompt)` (or `asyncio.run`); `query` is an async generator |
| Agent refuses to write a file you expected | `allowed_tools` omits `Write` | add `"Write"` (and/or `"Bash"`) to `allowed_tools` — deliberately |
| Agent stops mid-task | hit `max_turns=6` | raise `max_turns`; long tasks need more steps |
| Node present but wrong version errors | CLI needs a newer Node | update Node.js to the version the Claude Code CLI requires |

---

## 6. Experiments (make it yours)

1. **Grant Write, carefully.** Add `"Write"` to `allowed_tools` and change the
   task to "create a `NOTES.md` summarizing the folder." Watch the permission
   prompt fire (that's `permission_mode="default"` gating a risky action).
2. **Compare to your manual loop.** Re-implement this exact task with the raw
   `anthropic` SDK and a hand-written tool loop (your Tier 2 pattern). Count the
   lines and the context-management code you *didn't* have to write here.
3. **Lower the ceiling.** Set `max_turns=1` and give a task that genuinely needs
   two tool calls (list, then read). Confirm the agent stops early — the cap is a
   real backstop, independent of the model finishing.

## 7. Mastered when…
Your agent runs a multi-step task with **sane permissions**, and you can explain
how the SDK's **automatic context management** (compaction on long runs) and
**built-in tool loop** differ from the manual loops you wrote earlier — and why
it needs Node + the CLI while everything else is pure Python. Next: **Project 43**
onboards you to a *brand-new* framework (Pydantic-AI) by mapping it onto concepts
you already own.
