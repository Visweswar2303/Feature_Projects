# Project 44 — Capstone: cross-framework agent marketplace · Deep Walkthrough

> A router classifies each request and dispatches it to the best specialized
> agent — one a **plain Claude loop** (coding), one a **LangGraph** pipeline
> (research), one a **CrewAI** crew (content) — all behind ONE unified
> `run(request) -> str` interface. Proof you can mix frameworks pragmatically,
> the way real orgs actually end up.

---

## 1. The mental model

Real companies don't standardize on one agent framework. A coding helper, a
research pipeline, and a marketing-copy generator each fit a different tool — and
that's fine, *if* you hide the differences behind a common contract.

This capstone is a **router + a registry of agents**:
- **The router** is an LLM classifier. It reads the request and returns one of
  `coding` / `research` / `content` — structured output constrained to a schema.
- **The registry** maps each category to a `(label, function)` pair, where every
  function obeys the same signature: **`run(request: str) -> str`**.
- Each agent is built in a *different framework* internally, but from the
  caller's side they're indistinguishable — just `fn(request) -> str`.

```
                       request
                          │
                 ┌────────▼─────────┐
                 │  route(request)   │  LLM classifier, JSON schema → category
                 └────────┬──────────┘
            coding        │ research          content
          ┌───────────────┼──────────────────────┐
          ▼               ▼                       ▼
  coding_agent      research_agent          content_agent
  plain Claude      LangGraph               CrewAI crew
  loop (anthropic)  gather→synth            Copywriter
          │               │                       │
          └───────────────┴───────────┬───────────┘
                                       ▼
                    every agent: run(request) -> str   ← the unifying contract
```

This is Project 41's `run()` contract turned into a *product*: there it enabled a
fair bake-off; here it enables heterogeneous agents to live behind one endpoint.
If you understood 41, 44 is that idea shipped.

---

## 2. Code walkthrough (block by block)

### Shared client
```python
import anthropic
MODEL = "claude-opus-5-5"
client = anthropic.Anthropic()
```
- One module-level `anthropic` client, shared by the router and the two agents
  that use the raw SDK. `claude-opus-5-5` is the default model throughout.

### Agent 1 — plain Claude loop (coding)
```python
def coding_agent(request: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=700,
        system="You are a senior engineer. Answer coding questions with short code.",
        messages=[{"role": "user", "content": request}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")
```
- The simplest possible agent: **one `messages.create` call**, no framework. For a
  single-shot coding answer, that's all you need — don't reach for orchestration
  machinery a direct call handles.
- The `"".join(... if b.type == "text")` pattern (Project 1) extracts text from
  the content-block list.

### Agent 2 — LangGraph research pipeline
```python
def research_agent(request: str) -> str:
    import operator
    from typing import Annotated, TypedDict
    from langgraph.graph import END, START, StateGraph

    class S(TypedDict):
        q: str; facts: str; out: str
        log: Annotated[list, operator.add]

    def _ask(system, user):
        r = client.messages.create(model=MODEL, max_tokens=500, system=system,
                                   messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in r.content if b.type == "text")

    def gather(s): return {"facts": _ask("List key facts.", s["q"]), "log": ["g"]}
    def synth(s): return {"out": _ask("Summarize with citations.", s["facts"]), "log": ["s"]}

    g = StateGraph(S)
    g.add_node("gather", gather); g.add_node("synth", synth)
    g.add_edge(START, "gather"); g.add_edge("gather", "synth"); g.add_edge("synth", END)
    return g.compile().invoke({"q": request, "log": []})["out"]
```
- A two-node LangGraph pipeline: **gather facts → synthesize with citations**.
  Same `StateGraph` / `TypedDict` state / `Annotated[list, operator.add]` reducer
  pattern you know from Tier 4 and Project 41's `impl_langgraph.py`.
- **WHY imports are inside the function:** the framework is imported lazily, only
  when a `research` request actually arrives. If LangGraph isn't installed, the
  *other* agents still work — the import error surfaces only on a research
  request (and `main`'s try/except catches it). Pragmatic heterogeneity.
- Returns `...invoke(...)["out"]` — the synthesized brief, as a plain string.

### Agent 3 — CrewAI content crew
```python
def content_agent(request: str) -> str:
    from crewai import Agent, Crew, Process, Task
    llm = "anthropic/claude-opus-5-5"
    writer = Agent(role="Copywriter", goal="Write engaging marketing copy",
                   backstory="A punchy brand writer.", llm=llm, verbose=False)
    task = Task(description=f"Write marketing copy for: {request}",
                expected_output="Short, punchy copy.", agent=writer)
    crew = Crew(agents=[writer], tasks=[task], process=Process.sequential, verbose=False)
    return str(crew.kickoff())
```
- A one-agent CrewAI crew (Project 37's pattern, minimized). Note the **LiteLLM
  slash-prefixed model string** `"anthropic/claude-opus-5-5"` — different dialect
  from the raw SDK's `MODEL` above, same model. Lazy import again.
- `str(crew.kickoff())` normalizes CrewAI's output object to a string — satisfying
  the contract.

### The registry — the unifying contract made concrete
```python
REGISTRY = {
    "coding":   ("plain Claude loop", coding_agent),
    "research": ("LangGraph pipeline", research_agent),
    "content":  ("CrewAI crew", content_agent),
}
```
- A dict from category → `(human label, agent function)`. **Every value's
  function is `run(request) -> str`-shaped**, so the dispatcher can call any of
  them identically. Adding a fourth framework is a one-line registry entry.

### The router — LLM classification with a schema
```python
class Route(BaseModel):
    category: str   # 'coding' | 'research' | 'content'

def route(request: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=60,
        system=("Classify the request into exactly one: 'coding' (programming help), "
                "'research' (factual explanation), or 'content' (marketing/creative "
                "writing). JSON: category."),
        messages=[{"role": "user", "content": request}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Route.model_json_schema()}},
    )
    cat = Route.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).category
    return cat if cat in REGISTRY else "research"
```
- **The classifier is itself a Claude call**, constrained by `output_config`
  (structured outputs / JSON schema) so the reply is always `{"category": "..."}`
  — never prose. `max_tokens=60` because the answer is one word.
- **`return cat if cat in REGISTRY else "research"`** is a safety net: if the
  model ever returns an off-list label, it defaults to `research` rather than a
  `KeyError`. Defensive routing.

### The dispatch loop
```python
while True:
    req = input("request > ").strip()          # (EOF/Ctrl-C handled → "bye")
    if req.lower() in {"quit", "exit", "q"}: return
    if not req: continue
    cat = route(req)
    label, fn = REGISTRY[cat]
    print(f"   [routed to '{cat}' — {label}]")
    try:
        out = fn(req)
    except Exception as e:
        out = f"[{cat} agent error: {e}]"
    print(f"\n{out}\n")
```
- A REPL: read → **route** → **look up `(label, fn)`** → call `fn(req)` → print.
  The dispatcher doesn't know or care which framework `fn` uses — that's the
  payoff of the contract.
- **`try/except` around `fn(req)`** means a failure in one framework (e.g.
  CrewAI not installed) degrades to an error string for that request, not a crash
  of the whole marketplace — same robustness instinct as Project 41's `time_it`.

---

## 3. Running it

```bash
cd project_44_agent_marketplace
pip install -r requirements.txt     # anthropic, langgraph, crewai, pydantic, python-dotenv

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py          # interactive REPL — no CLI args; type requests, 'quit' to exit
```

Try one of each category (from the README):
- coding:   `how do I reverse a linked list in Python?`
- research: `explain how mRNA vaccines work`
- content:  `tagline for an eco water bottle`

> Lazy framework imports mean a missing framework only breaks *its* category.
> E.g. if `crewai` isn't installed, coding and research still work; a `content`
> request returns `[content agent error: No module named 'crewai']`.

---

## 4. Expected output (illustrative)

> Cannot be run live here (no API key). Illustrative only — wording varies; the
> **routing labels** and the unified flow are the fixed, teachable part.

```
Cross-framework agent marketplace. One endpoint routes to the right agent.
coding:   'how do I reverse a linked list in Python?'
research: 'explain how mRNA vaccines work'
content:  'tagline for an eco water bottle'

request > how do I reverse a linked list in Python?
   [routed to 'coding' — plain Claude loop]

def reverse(head):
    prev = None
    while head:
        head.next, prev, head = prev, head, head.next
    return prev

request > explain how mRNA vaccines work
   [routed to 'research' — LangGraph pipeline]

mRNA vaccines deliver a lipid-wrapped strand of messenger RNA that instructs
cells to make a harmless viral protein (e.g. the spike), which the immune
system then learns to recognize... Key points: [1] no live virus; [2] ...

request > tagline for an eco water bottle
   [routed to 'content' — CrewAI crew]

"Refill. Rethink. Repeat." — hydration that leaves nothing behind.

request > quit
```

### What to notice
- The **`[routed to '...' — ...]` line is the router's decision** — one Claude
  classification call per request, constrained to the three categories by the
  JSON schema. Misroutes (e.g. an ambiguous request) are the interesting failure
  mode to probe.
- **Three different frameworks produced those three answers**, yet the REPL
  called them identically via `REGISTRY[cat]`. The caller never branches on
  framework — that's the unified `run(request) -> str` contract delivering.
- Output is **normalized to a plain string** regardless of source (raw SDK text,
  LangGraph state field, `str(CrewOutput)`). Normalization is part of the
  contract, not an afterthought.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `[content agent error: No module named 'crewai']` on a content request | CrewAI not installed; imported lazily | `pip install -r requirements.txt`; other categories still work meanwhile |
| Everything routes to `research` | router returning off-list labels → the `else "research"` fallback | sharpen the classifier `system` prompt; check the request is actually ambiguous |
| `pydantic ValidationError` in `route` | classifier returned non-schema JSON | the `output_config` json_schema prevents this; confirm `MODEL` supports structured outputs |
| `litellm ... LLM Provider NOT provided` on content | CrewAI model missing the `anthropic/` prefix | it's `"anthropic/claude-opus-5-5"` in `content_agent` — keep the slash |
| Request misrouted (coding sent to content) | classifier genuinely unsure | add few-shot examples to the router prompt, or expand the category descriptions |
| REPL exits silently on Ctrl-D | `EOFError` handled as a clean `"bye"` | expected behaviour — it's the graceful-exit path |

---

## 6. Experiments (make it yours)

1. **Add a fourth agent + category.** Build a Pydantic-AI agent (Project 43),
   give it `run(request) -> str`, add `"summarize": ("Pydantic-AI", summ_agent)`
   to `REGISTRY`, and extend the router's category list. Confirm it dispatches —
   the whole system grew by ~3 lines.
2. **Confidence-gated routing.** Add a `confidence: float` field to `Route` and,
   when confidence is low, ask the user to disambiguate instead of guessing. Turns
   a blind classifier into a humble one.
3. **Log the routing.** Record every `(request, category, framework, latency)` to
   a file and review misroutes after a session. This is how you'd tune a real
   production router — with data, not vibes.

## 7. Mastered when…
A single endpoint **routes each request to the right agent regardless of its
underlying framework**, and you can explain the unified `run(request) -> str`
contract + registry + LLM router as the pattern that makes heterogeneous stacks
coexist. **You're framework-agnostic now** — the capstone of Tier 5 and the 50-
project ladder's multi-agent arc. From here, the frameworks are interchangeable
tools; the architecture (contracts, routing, graceful degradation) is what
carries over.
