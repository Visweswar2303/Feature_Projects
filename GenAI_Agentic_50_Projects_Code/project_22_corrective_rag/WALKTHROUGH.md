# Project 22 — Corrective RAG (CRAG) · Deep Walkthrough

> Your **first LangGraph build**. A graph that *grades* whether the retrieved
> chunks can actually answer the question. Relevant → answer from them.
> Irrelevant → self-correct: rewrite the query and fall back to web search. This
> is your first real agentic retrieval loop, and your first time thinking in
> nodes and edges.

---

## 1. The mental model

Plain RAG retrieves and generates — and happily answers from garbage context when
the corpus doesn't cover the question. **Corrective RAG** inserts a judge between
retrieve and generate, then *routes* on its verdict.

LangGraph models this as a **state machine**: a typed `State` dict flows through
**nodes** (functions that read state and return partial updates) along **edges**.
A **conditional edge** picks the next node from a routing function's return value.

```
          ┌─────────┐      ┌───────┐   relevant?  ┌──────────┐
  START ─▶│ retrieve│ ───▶ │ grade │ ──── yes ───▶│ generate │ ─▶ END
          └─────────┘      └───────┘              └──────────┘
                               │
                               └──── no ───▶ ┌──────────────┐ ─▶ END
                                             │ web_fallback │
                                             │ (rewrite +   │
                                             │  web search) │
                                             └──────────────┘
```

The corpus is tiny and about **one topic** (a product called WidgetPro), so
off-topic questions reliably trip the grader and exercise the correction path.
Built with **langgraph** (`StateGraph`, `START`, `END`, conditional edges) plus
**faiss + sentence-transformers** for local retrieval.

---

## 2. Code walkthrough (block by block)

### Imports, corpus, module-level index
```python
from langgraph.graph import END, START, StateGraph
...
CORPUS = [
    "Our product WidgetPro supports CSV and JSON import.",
    "WidgetPro's free tier allows up to 3 projects.",
    "WidgetPro integrates with Slack and email notifications.",
]

WEB_TOOLS = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 3}]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(CORPUS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))
```
- The client, embedder, and FAISS index are **module-level singletons** — built
  once, shared by every node. Nodes are plain functions, so they read these
  globals rather than carrying heavy objects through state.
- `WEB_TOOLS` declares Anthropic's **server-side web search tool**; `max_uses`
  caps how many searches one correction may run.

### The grader schema and the graph state
```python
class Grade(BaseModel):
    relevant: bool

class State(TypedDict):
    question: str
    docs: list[str]
    relevant: bool
    answer: str
```
- `Grade` is the structured-output schema for the relevance judge.
- `State` is the **typed dict passed between nodes.** Every node receives the
  whole state and returns a *partial* dict; LangGraph merges the return into the
  running state. The keys are the full vocabulary of what flows through the graph.

### Node: retrieve
```python
def retrieve(state: State) -> dict:
    q = embedder.encode([state["question"]], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(q, dtype="float32"), 2)
    docs = [CORPUS[i] for i in ids[0]]
    print(f"   [retrieve] {docs}")
    return {"docs": docs}
```
- Reads `state["question"]`, returns `{"docs": [...]}`. **It only returns the key
  it changed** — this partial-update pattern is the heart of LangGraph nodes.

### Node: grade (the correction trigger)
```python
def grade(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    resp = client.messages.create(
        model=MODEL, max_tokens=100,
        system="Judge if the context can answer the question. JSON: relevant (bool).",
        messages=[{"role": "user", "content": f"Q: {state['question']}\nCONTEXT:\n{ctx}"}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Grade.model_json_schema()}},
    )
    g = Grade.model_validate_json("".join(b.text for b in resp.content if b.type == "text"))
    print(f"   [grade] relevant={g.relevant}")
    return {"relevant": g.relevant}
```
- The LLM-as-judge: does this context *actually* support an answer? A structured
  `bool` keeps the verdict machine-readable for routing.

### Node: web_fallback (rewrite + search, with pause_turn loop)
```python
def web_fallback(state: State) -> dict:
    print("   [correct] local docs irrelevant -> web search")
    messages = [{"role": "user",
                 "content": f"Answer using web search, cite sources: {state['question']}"}]
    while True:
        resp = client.messages.create(
            model=MODEL, max_tokens=1000,
            system="Use web_search then answer with a Sources list.",
            tools=WEB_TOOLS, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "pause_turn":
            continue
        return {"answer": "".join(b.text for b in resp.content if b.type == "text")}
```
- Server-side web search can return `stop_reason == "pause_turn"` while it's
  mid-tool-use. The `while True` + `continue` **re-invokes with the accumulated
  messages** until the model finishes — the standard loop for the web search tool.

### Node: generate (grounded answer)
```python
def generate(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    resp = client.messages.create(
        model=MODEL, max_tokens=600,
        system="Answer using ONLY the context.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {state['question']}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}
```
- The happy path. "ONLY the context" forces grounding — reached only when the
  grader already confirmed the context is relevant.

### Routing + graph assembly
```python
def route(state: State) -> str:
    return "generate" if state["relevant"] else "web_fallback"

def build_graph():
    g = StateGraph(State)
    g.add_node("retrieve", retrieve)
    g.add_node("grade", grade)
    g.add_node("web_fallback", web_fallback)
    g.add_node("generate", generate)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", route,
                            {"generate": "generate", "web_fallback": "web_fallback"})
    g.add_edge("generate", END)
    g.add_edge("web_fallback", END)
    return g.compile()
```
| LangGraph piece | Role |
|-----------------|------|
| `StateGraph(State)` | declares the typed state shape |
| `add_node(name, fn)` | registers a step |
| `add_edge(START, "retrieve")` | entry point |
| `add_conditional_edges("grade", route, {...})` | `route`'s return string → next node |
| `add_edge("generate", END)` | terminal edges |
| `.compile()` | freezes the graph into a runnable |

The dict in `add_conditional_edges` maps the router's return values to node
names — the single branch point of the whole CRAG pattern.

### Driving it
```python
out = graph.invoke({"question": q})
print(f"\nclaude > {out['answer']}\n")
```
- `graph.invoke({...})` seeds the initial state and runs to `END`; the final
  state's `answer` is whatever node reached END last.

---

## 3. Running it

```bash
cd project_22_corrective_rag
pip install -r requirements.txt       # adds langgraph on top of anthropic/faiss/...

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
A key is required: grading, generating, and the web fallback are all API calls.
The web fallback uses Anthropic's server-side web search tool (billed per use).
First run downloads the embedder.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The `[bracketed]` trace lines are the
> node prints; wording of answers varies.

```
Corrective RAG (LangGraph). In-corpus Qs answer locally; off-topic trigger web.
In-corpus: 'What does WidgetPro's free tier allow?'
Off-topic: 'Who won the last football world cup?'

you > What does WidgetPro's free tier allow?
   [retrieve] ["WidgetPro's free tier allows up to 3 projects.", 'Our product WidgetPro supports CSV and JSON import.']
   [grade] relevant=True

claude > WidgetPro's free tier allows up to 3 projects.

you > Who won the last football world cup?
   [retrieve] ['WidgetPro integrates with Slack and email notifications.', 'Our product WidgetPro supports CSV and JSON import.']
   [grade] relevant=False
   [correct] local docs irrelevant -> web search

claude > Argentina won the most recent FIFA World Cup, defeating France on penalties.
Sources:
- https://www.fifa.com/...

you > quit
```

### What to notice
- Both questions **retrieve something** — vector search always returns its top-2.
  The difference is the **grader**: `relevant=True` routes to `generate`,
  `relevant=False` routes to `web_fallback`.
- The off-topic question's retrieved chunks are visibly irrelevant (WidgetPro
  notifications) — exactly why grading, not retrieval, is the control point.
- The fallback answer ends with a **Sources** list; the in-corpus answer stays
  strictly inside the three-line corpus.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key | export it or use a `.env` |
| `KeyError: 'relevant'` in `route` | `grade` didn't return `relevant` | ensure every node returns the keys its successors read |
| Web fallback never returns | ignored `pause_turn` | keep the `while True` + `continue` loop; append `resp.content` each pass |
| In-corpus question wrongly routed to web | grader too strict | soften the grader prompt or retrieve more chunks (`k`) |
| `web_search` tool type rejected | wrong/stale tool version string | use the exact `web_search_20260209` type your SDK supports |
| Graph won't compile | node name in a conditional map not registered | every value in `add_conditional_edges`'s dict must be an `add_node` name |

---

## 6. Experiments (make it yours)

1. **Visualise the graph.** Print `graph.get_graph().draw_ascii()` (or
   `.draw_mermaid()`) and confirm the picture matches the diagram in §1.
2. **Add a rewrite node.** Split `web_fallback` into a `rewrite` node (clean the
   query) feeding a separate `web_search` node — the classic CRAG shape — and
   watch state flow through both.
3. **Trace the branch.** Log `state["relevant"]` and the chosen route for a batch
   of 5 in-corpus and 5 off-topic questions; measure the grader's accuracy at
   routing.

## 7. Mastered when…
On an out-of-corpus question the graph detects irrelevance and self-corrects to a
web fallback — and you can name every piece of LangGraph it used (`StateGraph`,
nodes, edges, conditional edges, `START`/`END`, `.compile()`, `.invoke()`).
**You now think in graphs.** Next: **Project 23 (Self-RAG)** adds two more
decisions — whether to retrieve *at all*, and a post-answer groundedness check
that loops back for more evidence when the answer isn't supported.
