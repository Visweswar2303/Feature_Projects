# Project 11 — Web Search + Fetch Agent · Deep Walkthrough

> Give the agent real reach with Claude's **server-side** `web_search` and
> `web_fetch` tools — executed on Anthropic's infrastructure, no separate search
> API key. The lesson is tool *design* and *grounding*: cap usage, require cited
> sources.

---

## 1. The mental model

Project 9's tools were **client-side**: the model asks, *you* run the code, you
feed the result back over several round-trips. Server-side tools invert that —
you *declare* them, and Anthropic runs the search/fetch loop **inside the same
response**. The results come back as content blocks; you mostly just read the
final text.

```
   client-side tool (P9)              server-side tool (P11)
   ──────────────────────             ─────────────────────────
   model: "call calculator"           model: "call web_search"
   YOU run it ───────────┐            ANTHROPIC runs it  ┐
   feed tool_result back ┘            results inline     │
   (your loop, many calls)            (one call; maybe   │
                                       pause_turn to      │
                                       resume) ───────────┘
```

Two controls make this production-safe:
- **`max_uses`** caps how many searches/fetches the model may run — bounding cost
  and latency.
- A **system prompt that demands a `Sources:` list** forces *grounding*: the
  answer must point at the pages it actually used.

---

## 2. Code walkthrough (block by block)

### Declaring the server-side tools
```python
MODEL = "claude-opus-5-5"

WEB_TOOLS = [
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 4},
    {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3},
]
```

| Field | Meaning |
|-------|---------|
| `type` | the **versioned** server-tool identifier — pins the tool's behaviour (unlike a client tool, there's no `input_schema`; Anthropic owns it) |
| `name` | the name that appears in the response blocks |
| `max_uses` | hard cap on invocations this turn — your main cost/latency lever |

- Note there is **no `input_schema`**: server-side tools are defined by Anthropic,
  so you only reference them by `type`/`name`. Compare to the hand-written schemas
  in Project 9.

### The grounding system prompt
```python
SYSTEM = (
    "You are a research assistant. Use web_search to find current information and "
    "web_fetch to read promising pages. Always finish with a short answer followed "
    "by a 'Sources:' list of the URLs you actually used. If unsure, say so."
)
```
- This is the **tool-design lesson**: tools give reach, but the prompt sets the
  *discipline* — search then fetch, cite what you used, admit uncertainty.
  Without "Sources:", you get fluent answers you can't verify.

### The call — and why there's still a loop
```python
def research(client, question: str) -> str:
    messages = [{"role": "user", "content": question}]
    while True:
        resp = client.messages.create(
            model=MODEL, max_tokens=2048, system=SYSTEM,
            tools=WEB_TOOLS, messages=messages,
        )
        for block in resp.content:
            if block.type == "server_tool_use":
                print(f"   [{block.name}] {block.input}")

        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason == "pause_turn":
            continue
        return "".join(b.text for b in resp.content if b.type == "text")
```
- Unlike Project 9, you **don't dispatch anything** — there are no `tool_result`
  blocks to build. The searches already ran server-side.
- `server_tool_use` blocks are surfaced only to **show** what the model did (which
  queries, which URLs). They're observability, not control.
- `stop_reason == "pause_turn"` is the one bit of looping: on long server-tool
  runs the API pauses and hands the turn back. You append the partial assistant
  content and **call again to resume** — the `while True` + `continue` does that.
  Any other stop reason (`end_turn`) means the answer is ready.

---

## 3. Running it

```bash
cd project_11_web_agent
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
Only `anthropic` + `python-dotenv` are needed — **no** search-provider key,
because search runs server-side. Ask a current-events question at `you >`.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Real queries, URLs, and wording depend
> on live search results; this shows the *flow*.

```
Web research agent (server-side search + fetch). Ask a question, or 'quit'.
Try: 'What are the headline features of the latest Python release?'

you > What are the headline features of the latest Python release?

   [web_search] {'query': 'latest Python release features'}
   [web_fetch] {'url': 'https://docs.python.org/3/whatsnew/...'}
   [web_search] {'query': 'Python 3.x new features highlights'}

claude > The latest stable Python release highlights a faster interpreter, an
improved error-message experience, and several standard-library additions. Key
points:
- Interpreter speedups over the prior series.
- Clearer tracebacks pinpointing the exact sub-expression.
- New typing and stdlib conveniences.

Sources:
- https://docs.python.org/3/whatsnew/...
- https://www.python.org/downloads/

you > quit
```

### What to notice
- The `[web_search]` / `[web_fetch]` lines came from **one** `create` call — the
  server ran the loop. You never built a `tool_result`.
- It searched first, then fetched a promising page, then searched again — the
  model decides the mix, bounded by `max_uses` (≤4 searches, ≤3 fetches).
- The answer ends with **`Sources:`** because the system prompt demanded it. That
  list is the grounding — check the URLs, don't trust the prose alone.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| 400 "unknown tool type" on `web_search_20260209` | SDK too old, or the dated type isn't enabled for your account | upgrade `anthropic`; confirm web tools are available to your key |
| Answer has no `Sources:` list | model skipped the instruction on a short question | strengthen the system prompt, or re-ask; it's a grounding failure to flag |
| Runs forever / high cost | `max_uses` too high or absent | keep `max_uses` tight (4 / 3 here) |
| Loop spins on `pause_turn` without ending | partial assistant content not appended before retry | append `resp.content` each iteration, then `continue` (as written) |
| "Information unavailable" answers | query too niche or search returned little | rephrase the question; the model is told to say when unsure |
| `AuthenticationError` | key missing | export `ANTHROPIC_API_KEY` |

---

## 6. Experiments (make it yours)

1. **Starve it.** Set `web_search` `max_uses` to `1`. Ask a question needing
   several searches and watch answer quality drop — you can *feel* the cost /
   quality trade-off the cap controls.
2. **Tighten grounding.** Edit `SYSTEM` to require an inline `[n]` citation after
   every factual sentence, with a numbered `Sources:` list. See how much more
   verifiable (and verbose) the output becomes.
3. **Build the hand-wrapped version (as the README suggests).** Replace the
   server tools with a client-side `web_search` tool backed by a search API
   (e.g. Tavily) plus your own fetcher, reusing the Project 9 loop. Diff the two:
   you'll trade setup and keys for full control.

## 7. Mastered when…
The agent answers a current-events question with correct, **cited** sources and
stays within its `max_uses` caps. Next: **Project 12** stops trusting tools to
just work — it hardens a *flaky* tool with Pydantic validation, retries with
backoff, and errors returned as data the agent can recover from.
