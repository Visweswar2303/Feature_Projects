# Project 33 — Subgraphs & hierarchical teams · Deep Walkthrough

> Compose graphs **inside** graphs. A top-level pipeline delegates to a *research
> team* and a *writing team*, and each team is itself a compiled subgraph with
> its own state and its own internal steps. This is how you scale multi-agent
> systems without one giant flat graph — each team is built and tested on its own.

---

## 1. The mental model

A compiled LangGraph is **just a runnable**. So anything that can call
`.invoke(...)` can embed it — including a node in *another* graph. That's a
subgraph: a self-contained mini-pipeline (its own `TypedDict` state, its own
nodes and edges) that a parent graph uses as a single black-box node.

The important discipline is **state encapsulation**. The research team has a
`ResearchState`; the writing team has a `WritingState`; the top level has its own
`State`. A wrapper node at each boundary **maps** the parent's state into the
child's input, runs the child, and **maps the child's output back** into the
parent. Neither team knows about the other — you can swap, test, or add a team in
isolation.

```
 ┌──────────────────────────── TOP-LEVEL graph (State: topic, research, article) ─────────────────┐
 │                                                                                                 │
 │  START ─▶ research_team ─────────────────▶ writing_team ─────────────────▶ END                 │
 │              │ (wrapper node)                   │ (wrapper node)                                │
 │              │ maps topic→child,                │ maps research→child,                          │
 │              │ child.research→parent            │ child.article→parent                          │
 └──────────────┼──────────────────────────────────┼──────────────────────────────────────────────┘
                ▼                                    ▼
   ┌───── research subgraph ─────┐       ┌────── writing subgraph ──────┐
   │ (ResearchState)             │       │ (WritingState)               │
   │ START ─▶ gather ─▶ condense │       │ START ─▶ draft ─▶ polish ─▶  │
   │          ─▶ END             │       │          END                 │
   └─────────────────────────────┘       └──────────────────────────────┘
      haiku: 5 facts                          haiku: write draft
      opus:  condense to bullets              opus:  polish article
```

Note each team uses model tiering internally: a cheap `claude-haiku-5-5` first
pass, a strong `claude-opus-5-5` refine.

---

## 2. Code walkthrough (block by block)

### A shared helper for model calls
```python
MODEL = "claude-opus-5-5"
WORKER = "claude-haiku-5-5"

def ask(model: str, system: str, user: str, max_tokens: int = 400) -> str:
    resp = client.messages.create(
        model=model, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")
```
- One `ask(...)` helper keeps the node bodies tiny and lets each node pick its
  model (`WORKER` vs `MODEL`).

### Top-level state
```python
class State(TypedDict):
    topic: str
    research: str
    article: str
```
- The parent only cares about three things. It never sees the teams' internal
  scratch fields — that's encapsulation.

### Research team — an independent subgraph
```python
class ResearchState(TypedDict):
    topic: str
    raw: str
    research: str

def rt_gather(s: ResearchState) -> dict:
    return {"raw": ask(WORKER, "List 5 key facts about the topic.", s["topic"])}

def rt_condense(s: ResearchState) -> dict:
    return {"research": ask(MODEL, "Condense these facts into tight bullet points.", s["raw"])}

def build_research_team():
    g = StateGraph(ResearchState)
    g.add_node("gather", rt_gather)
    g.add_node("condense", rt_condense)
    g.add_edge(START, "gather")
    g.add_edge("gather", "condense")
    g.add_edge("condense", END)
    return g.compile()
```
- A complete graph on its own: `gather` (cheap model, raw facts) → `condense`
  (strong model, tight bullets). `build_research_team()` returns a **compiled
  runnable**. You could `build_research_team().invoke({"topic": "..."})` and test
  it with zero knowledge of the parent.

### Writing team — another independent subgraph
```python
class WritingState(TypedDict):
    research: str
    draft: str
    article: str

def wt_draft(s: WritingState) -> dict:
    return {"draft": ask(WORKER, "Write a short article from these notes.", s["research"])}

def wt_polish(s: WritingState) -> dict:
    return {"article": ask(MODEL, "Polish this article for clarity and flow.", s["draft"])}

def build_writing_team():
    g = StateGraph(WritingState)
    g.add_node("draft", wt_draft)
    g.add_node("polish", wt_polish)
    g.add_edge(START, "draft")
    g.add_edge("draft", "polish")
    g.add_edge("polish", END)
    return g.compile()
```
- Same shape: `draft` (cheap) → `polish` (strong). Its input is `research`; its
  output is `article`. It has no idea where `research` came from.

### Wrapper nodes — the parent/child boundary
```python
def research_node(state: State) -> dict:
    print("   [research team running]")
    out = build_research_team().invoke({"topic": state["topic"]})
    return {"research": out["research"]}

def writing_node(state: State) -> dict:
    print("   [writing team running]")
    out = build_writing_team().invoke({"research": state["research"]})
    return {"article": out["article"]}
```
- **This is the subgraph-embedding pattern.** Each wrapper:
  1. maps the parent `State` into the child's input (`{"topic": ...}` /
     `{"research": ...}`),
  2. `.invoke(...)`s the compiled subgraph,
  3. maps the one field it cares about from the child's output back into the
     parent (`{"research": ...}` / `{"article": ...}`).
- The subgraph's other fields (`raw`, `draft`) stay inside the child and never
  pollute the parent state. That explicit boundary mapping is the whole lesson.

### Top-level graph embeds the teams as nodes
```python
def build_top():
    g = StateGraph(State)
    g.add_node("research_team", research_node)
    g.add_node("writing_team", writing_node)
    g.add_edge(START, "research_team")
    g.add_edge("research_team", "writing_team")
    g.add_edge("writing_team", END)
    return g.compile()
```
- From the top level's point of view it's a trivial two-node line — the
  complexity is hidden inside each team. That hiding is exactly the modularity
  payoff.

### Driver
```python
out = top.invoke({"topic": topic})
print(f"\nARTICLE >\n{out['article']}\n")
```

---

## 3. Running it

```bash
cd project_33_subgraphs
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. The article text varies; the two-team
> trace order is fixed.

```
Hierarchical teams (research team subgraph -> writing team subgraph).
Try: 'the benefits of interval training'

topic > the benefits of interval training
   [research team running]
   [writing team running]

ARTICLE >
Interval training — alternating hard efforts with recovery — delivers a lot of
fitness in little time. Studies link it to better VO2 max, improved insulin
sensitivity, and steady fat loss, often in sessions under 25 minutes...

topic > quit
bye
```

### What to notice
- The two trace lines appear **in order**: the whole research subgraph
  (`gather → condense`) runs and returns before the writing subgraph starts. The
  parent sees each team as one atomic node.
- You never see `raw` or `draft` in the output — those stayed encapsulated inside
  their teams. Only `research` and `article` crossed the boundaries, because the
  wrappers mapped exactly those.
- The final `article` reflects two internal refinements per team (cheap draft →
  strong polish), even though the top-level graph has only two nodes.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `KeyError` inside a subgraph | Wrapper mapped the wrong field into the child's input | Match the child's input key exactly (`{"topic": ...}`, `{"research": ...}`) |
| Parent `State` missing `article`/`research` | Wrapper didn't map the child's output back | Return `{"research": out["research"]}` / `{"article": out["article"]}` from the wrapper |
| Subgraph internal fields leak into parent | Returned the child's whole output dict | Return only the parent fields you want to surface |
| Writing team runs on empty notes | `research` not populated before `writing_node` | Keep the `research_team → writing_team` edge order |
| Recompiling subgraphs every call feels wasteful | `build_*_team()` called inside the node | Fine for a demo; cache the compiled graph at module scope to optimize |
| `AuthenticationError` | `ANTHROPIC_API_KEY` unset | export the key or use `.env` |

---

## 6. Experiments (make it yours)

1. **Add a third team.** Build a `fact_check_team` subgraph (`verify → flag`) and
   insert it between research and writing — *without touching the other two
   teams*. That isolation is the entire point of subgraphs.
2. **Test a team alone.** In a scratch script, call
   `build_research_team().invoke({"topic": "coffee"})` and print its output —
   prove a subgraph is independently runnable.
3. **Cache the compiled subgraphs.** Move `build_research_team()` /
   `build_writing_team()` to module level and reuse the compiled objects in the
   wrappers; observe there's no behavioral change, just less rebuild work.

## 7. Mastered when…
You can add a new team as a subgraph without touching the existing ones, and you
can explain the state-mapping contract at each parent/child boundary. Next:
**Project 34** uses a cyclic graph for **debate** — a proposer and a skeptic loop
through rounds while a judge decides when they've converged.
