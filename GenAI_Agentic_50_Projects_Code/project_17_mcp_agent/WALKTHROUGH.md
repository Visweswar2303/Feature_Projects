# Project 17 — Connect Real Tools via MCP · Deep Walkthrough

> Instead of hand-wrapping every tool, connect the agent to a standardized **MCP
> server** (the official filesystem server) and **discover** its tools at runtime.
> The agent code barely changes when you swap servers — that's the promise of the
> Model Context Protocol.

---

## 1. The mental model

In Projects 9–15 you wrote every tool's schema and dispatch by hand. MCP
externalizes that: a *server* exposes tools over a protocol, and your *client*
asks the server what tools exist, then calls them through the server. You write
no bespoke tool glue — only a translation layer and the same ReAct loop.

```
   ┌── your process (client) ──────────────┐     ┌── MCP server (subprocess) ──┐
   │  stdio_client ─ ClientSession          │◀───▶│  npx @modelcontextprotocol/ │
   │    1. initialize()                     │stdio│      server-filesystem       │
   │    2. list_tools()  ───────────────────┼────▶│  exposes: read_file,         │
   │       translate → Anthropic schemas    │     │  write_file, list_directory… │
   │    3. Claude loop: tool_use?           │     │                              │
   │    4. call_tool(name, input) ──────────┼────▶│  runs it (scoped to SANDBOX) │
   └───────────────────────────────────────┘     └──────────────────────────────┘
```

Key ideas:
- Tools come **from the server**, discovered via `list_tools()` — not hard-coded.
- The server runs as a **subprocess over stdio** (hence the Node.js prerequisite).
- Scope it tightly: the filesystem server is pointed at one `SANDBOX` directory.

---

## 2. Code walkthrough (block by block)

### Launching the server, scoped to a sandbox
```python
MODEL = "claude-opus-5-5"

SANDBOX = Path(__file__).parent / "mcp_sandbox"
SANDBOX.mkdir(exist_ok=True)
(SANDBOX / "todo.txt").write_text("- buy milk\n- read MCP spec\n", encoding="utf-8")

SERVER = StdioServerParameters(
    command="npx",
    args=["-y", "@modelcontextprotocol/server-filesystem", str(SANDBOX)],
)
```
- `StdioServerParameters` describes **how to start the server**: run `npx` (Node),
  which fetches and launches the official filesystem server, handing it **only**
  `SANDBOX` as its allowed root. Never hand an MCP server your whole drive.
- This is why Node.js is a hard prerequisite — the server is a Node package.

### Translating MCP tool defs to Anthropic schemas
```python
def mcp_tools_to_anthropic(mcp_tools) -> list[dict]:
    return [
        {"name": t.name, "description": t.description or "", "input_schema": t.inputSchema}
        for t in mcp_tools
    ]
```
- The one piece of glue you *do* write: map each MCP tool's `name`,
  `description`, and `inputSchema` into the `{"name","description","input_schema"}`
  shape the Anthropic API expects. This is the bridge between the two standards.

| MCP field | Anthropic field |
|-----------|-----------------|
| `t.name` | `name` |
| `t.description` | `description` |
| `t.inputSchema` | `input_schema` |

### The async session: connect → discover → loop
```python
async def run(task: str) -> str:
    client = anthropic.Anthropic()
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            listed = await session.list_tools()
            tools = mcp_tools_to_anthropic(listed.tools)
            print(f"   [MCP server exposes {len(tools)} tools: "
                  f"{', '.join(t['name'] for t in tools)}]")
```
- Everything is **async** — the MCP SDK is built on asyncio. `stdio_client` spawns
  the server and gives you read/write streams; `ClientSession` wraps the protocol.
  Both are context managers, so the subprocess is cleaned up on exit.
- `session.initialize()` does the MCP handshake. `session.list_tools()` is the
  **discovery** step — the agent learns its toolset at runtime instead of you
  declaring it.

### The tool loop — calling through the server
```python
            messages = [{"role": "user", "content": task}]
            for _ in range(8):
                resp = client.messages.create(
                    model=MODEL, max_tokens=1024, tools=tools, messages=messages
                )
                messages.append({"role": "assistant", "content": resp.content})
                if resp.stop_reason != "tool_use":
                    return "".join(b.text for b in resp.content if b.type == "text")

                results = []
                for b in resp.content:
                    if b.type == "tool_use":
                        print(f"   [call] {b.name}({b.input})")
                        mcp_result = await session.call_tool(b.name, b.input)
                        text = "".join(c.text for c in mcp_result.content if c.type == "text")
                        results.append({"type": "tool_result",
                                        "tool_use_id": b.id, "content": text})
                messages.append({"role": "user", "content": results})
            return "[stopped: too many steps]"
```
- The loop is **structurally identical to Project 9** — the only change is the
  dispatch line: instead of your `DISPATCH[name](input)`, it's
  `await session.call_tool(b.name, b.input)`. The server executes the tool.
- MCP returns results as content blocks too; you pull the `text` out and wrap it
  in a standard `tool_result` with the matching `tool_use_id`.
- Bounded at 8 iterations, same safety valve as every tool loop in this tier.

### Bridging sync and async
```python
answer = asyncio.run(run(task))
```
- `main()` is a normal sync REPL; each task runs the async `run` via
  `asyncio.run`, which spins up the event loop, connects to the server, and tears
  it down per task.

---

## 3. Running it

```bash
cd project_17_mcp_agent
pip install -r requirements.txt       # installs the `mcp` Python SDK

# PREREQUISITE: Node.js must be installed — the filesystem server runs via npx.
node --version                        # confirm Node is available

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
`requirements.txt` adds `mcp>=1.0`. **Node.js is required** — the first run may
pause while `npx` downloads `@modelcontextprotocol/server-filesystem`. Give the
agent a filesystem task at `task >`.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The tool list and wording depend on the
> server version; this shows discovery → multi-tool chain.

```
MCP filesystem agent. The agent uses tools discovered from the server.
Try: 'List the files in the sandbox and read todo.txt, then add a line to it
saying "- try project 18".'

task > List the files in the sandbox and read todo.txt, then add a line to it saying "- try project 18".

   [MCP server exposes 11 tools: read_file, read_multiple_files, write_file,
    edit_file, create_directory, list_directory, directory_tree, move_file,
    search_files, get_file_info, list_allowed_directories]
   [call] list_directory({'path': '.'})
   [call] read_file({'path': 'todo.txt'})
   [call] edit_file({'path': 'todo.txt', 'edits': [{'oldText': '- read MCP spec\n', 'newText': '- read MCP spec\n- try project 18\n'}]})

claude > The sandbox contains todo.txt. It listed:
- buy milk
- read MCP spec
I've appended "- try project 18" to it. The file now has three items.

task > quit
```

### What to notice
- The `[MCP server exposes N tools: …]` line is **discovery** — you never declared
  any of those tools; the server advertised them and the model chose among them.
- The model **chained** `list_directory` → `read_file` → `edit_file` to satisfy
  the request, exactly like Project 9 — but every `[call]` was executed by the
  server, not your code.
- Everything stayed inside `mcp_sandbox/` because the server was scoped to it. A
  path outside would be refused by the server.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `FileNotFoundError: npx` / server won't start | Node.js not installed or not on PATH | install Node.js; confirm with `node --version` |
| Long pause on first run | `npx` downloading the server package | expected once; it's cached afterward |
| `ModuleNotFoundError: mcp` | Python MCP SDK missing | `pip install -r requirements.txt` |
| Tools list is empty | `initialize()`/`list_tools()` failed silently | ensure the server launched; check `SANDBOX` path is valid |
| Server refuses a path | model tried to touch a file outside `SANDBOX` | expected — scope is working; keep the task inside the sandbox |
| `RuntimeError: event loop` | mixing sync/async incorrectly | keep tasks going through `asyncio.run(run(task))` |

---

## 6. Experiments (make it yours)

1. **Swap the server (mastery check).** Replace the filesystem server in `SERVER`
   with another MCP server (e.g. a SQLite server) and a matching task. Confirm the
   agent uses its tools with **zero** changes to your loop or dispatch — only the
   `SERVER` line changed.
2. **Print the schemas.** After `list_tools()`, print one tool's full
   `inputSchema`. Compare it to the hand-written schemas you wrote in Project 9 —
   same shape, now authored by the server.
3. **Tighten the sandbox.** Point `SANDBOX` at an empty subfolder and ask the
   agent to read a file outside it. Watch the server refuse, and note that the
   security boundary lives in the *server*, not your prompt.

## 7. Mastered when…
You can point the agent at a **new MCP server** and it uses the tools with zero
bespoke wrapping code. Next: **Project 18** is the Tier 2 capstone — one agent
that *plans* subtopics, *gathers* with web tools, *drafts and reflects*, and
*remembers*, combining everything you've built into a cited research brief.
