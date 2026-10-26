# Project 23 — Self-RAG · Deep Walkthrough

> Two decisions beyond Corrective RAG. **(1)** Decide whether to retrieve *at
> all* — simple questions skip it. **(2)** After answering, *check* the answer is
> actually supported by the evidence; if not, loop back and retrieve more. The
> loop is **bounded** so it can't spin forever.

---

## 1. The mental model

Corrective RAG (Project 22) always retrieved, then graded the *context*. Self-RAG
adds a gate before retrieval and a verifier after generation:

```
                  need retrieval?
          ┌──────── no ─────────▶ direct_answer ─▶ END
  START ─▶ router
          └──────── yes ────────▶ retrieve ─▶ answer ─▶ check_grounded
                                     ▲                       │
                                     │   grounded? no        │ grounded? yes
                                     │   AND tries left       ▼
                                     └───────────────────────  END
                                         (retrieve MORE, k+1)
```

Two LLM-as-judge gates frame a retrieval core:
- **Router** — "does this need a knowledge base?" `2+2` doesn't; "how tall is the
  Eiffel Tower?" does. Skipping retrieval saves a round-trip and avoids dragging
  irrelevant context into a trivial answer.
- **Groundedness check** — "is the answer fully supported by the context?" If
  not, loop back and retrieve *more* (`k` grows each pass). This is
  **hallucination gating**: an unsupported claim doesn't ship, it triggers more
  evidence.

The loop is bounded by `MAX_TRIES` so a stubbornly ungrounded answer eventually
exits rather than looping forever. Built with **langgraph** + **faiss +
sentence-transformers**.

---

## 2. Code walkthrough (block by block)

### Config, corpus, index
```python
MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
MAX_TRIES = 2

CORPUS = [
    "The Eiffel Tower is 330 metres tall including antennas.",
    "The Great Wall of China is over 21,000 km long in total.",
    "Mount Everest's summit is 8,849 metres above sea level.",
]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(CORPUS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))
```
- `MAX_TRIES = 2` is the loop bound — the single most important safety knob.
- Three crisp factual sentences make the groundedness check easy to reason about.

### A reusable yes/no judge
```python
class YesNo(BaseModel):
    value: bool

def _yesno(system: str, user: str) -> bool:
    resp = client.messages.create(
        model=MODEL, max_tokens=80, system=system,
        messages=[{"role": "user", "content": user}],
        output_config={"format": {"type": "json_schema",
                                  "schema": YesNo.model_json_schema()}},
    )
    return YesNo.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).value
```
- Both gates are the same shape: a boolean judgment. `_yesno` factors that out —
  pass a different `system` prompt to ask a different yes/no question. Clean reuse.

### Graph state (richer than CRAG's)
```python
class State(TypedDict):
    question: str
    need_retrieval: bool
    docs: list[str]
    answer: str
    grounded: bool
    tries: int
    k: int
```
- Two new control fields vs Project 22: **`tries`** (loop counter) and **`k`**
  (how many chunks to pull — it *grows* on each failed grounding check).

### Node: router (retrieve-or-not + init counters)
```python
def router(state: State) -> dict:
    need = _yesno(
        "Does answering this need looking up facts in a knowledge base? JSON: value(bool).",
        state["question"],
    )
    print(f"   [route] need_retrieval={need}")
    return {"need_retrieval": need, "tries": 0, "k": 1}
```
- Besides the verdict, the router **initialises** `tries=0` and `k=1`. Starting
  `k` at 1 means the first retrieval is deliberately narrow; the loop widens it
  only if grounding fails.

### Nodes: direct_answer / retrieve / answer
```python
def direct_answer(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        messages=[{"role": "user", "content": state["question"]}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}

def retrieve(state: State) -> dict:
    k = min(state["k"], len(CORPUS))
    q = embedder.encode([state["question"]], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(q, dtype="float32"), k)
    docs = [CORPUS[i] for i in ids[0]]
    print(f"   [retrieve k={k}] {docs}")
    return {"docs": docs}

def answer(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        system="Answer using ONLY the context. If insufficient, say so.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {state['question']}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text"),
            "tries": state["tries"] + 1}
```
- `direct_answer` has **no system prompt and no context** — a plain model answer
  for questions that never needed a knowledge base.
- `retrieve` clamps `k` to the corpus size with `min(...)` so it can't overshoot.
- `answer` **increments `tries`** — the loop counter advances exactly once per
  answer attempt. Its prompt invites "say so" if context is thin, which the
  grounding check then catches honestly.

### Node: check_grounded (the hallucination gate)
```python
def check_grounded(state: State) -> dict:
    ctx = "\n".join(state["docs"])
    grounded = _yesno(
        "Is the ANSWER fully supported by the CONTEXT? JSON: value(bool).",
        f"CONTEXT:\n{ctx}\n\nANSWER:\n{state['answer']}",
    )
    print(f"   [grounded] {grounded}")
    return {"grounded": grounded, "k": state["k"] + 1}
```
- Returns the verdict **and bumps `k`** so the *next* retrieval (if the loop
  repeats) pulls one more chunk. Widening the window is the correction mechanism.

### Routers + graph assembly (two branch points, one a loop)
```python
def route_need(state: State) -> str:
    return "retrieve" if state["need_retrieval"] else "direct_answer"

def route_grounded(state: State) -> str:
    if state["grounded"] or state["tries"] >= MAX_TRIES:
        return END
    return "retrieve"

def build_graph():
    g = StateGraph(State)
    for name, fn in [("router", router), ("direct_answer", direct_answer),
                     ("retrieve", retrieve), ("answer", answer),
                     ("check_grounded", check_grounded)]:
        g.add_node(name, fn)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", route_need,
                            {"retrieve": "retrieve", "direct_answer": "direct_answer"})
    g.add_edge("direct_answer", END)
    g.add_edge("retrieve", "answer")
    g.add_edge("answer", "check_grounded")
    g.add_conditional_edges("check_grounded", route_grounded,
                            {"retrieve": "retrieve", END: END})
    return g.compile()
```
| Branch | Logic |
|--------|-------|
| `route_need` | retrieve vs skip, from the router's verdict |
| `route_grounded` | **grounded OR out of tries → END; else loop back to `retrieve`** |

The second conditional edge pointing back to `retrieve` is what makes this a
**cyclic** graph — the first loop you've built. The `tries >= MAX_TRIES` clause
is the brake that guarantees termination. Note `END` is used directly as a key in
the conditional-edges map, not a string.

---

## 3. Running it

```bash
cd project_23_self_rag
pip install -r requirements.txt       # langgraph, anthropic, faiss-cpu, sentence-transformers

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
A key is required — the router, answerer, and both judges are API calls. First
run downloads the embedder.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The `[bracketed]` lines are node
> traces; answer wording varies.

```
Self-RAG. Simple Qs skip retrieval; fact Qs retrieve + verify grounding.
Simple: 'What is 2+2?'   Fact: 'How tall is the Eiffel Tower?'

you > What is 2+2?
   [route] need_retrieval=False

claude > 2 + 2 = 4.

you > How tall is the Eiffel Tower?
   [route] need_retrieval=True
   [retrieve k=1] ['The Eiffel Tower is 330 metres tall including antennas.']
   [grounded] True

claude > The Eiffel Tower is 330 metres tall, including its antennas.

you > quit
```

### What to notice
- `What is 2+2?` → **`need_retrieval=False`** → straight to `direct_answer`, no
  retrieval, no grounding check. The router earned its keep.
- The fact question retrieved with **`k=1`**, the answer was judged
  **`grounded=True`**, and the loop exited immediately — the happy path for a
  well-covered question.
- Ask something the corpus *half*-covers and you may see `[grounded] False`
  followed by a second `[retrieve k=2]` — the loop widening the window — before
  it either succeeds or hits `MAX_TRIES` and stops.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key | export it or use a `.env` |
| Graph loops forever | `tries` never incremented / bound removed | keep the `+ 1` in `answer` and the `tries >= MAX_TRIES` clause |
| Everything routes to retrieval | router prompt too eager | tighten "needs looking up facts"; test with `2+2` |
| `k` exceeds corpus → faiss error | didn't clamp | keep `k = min(state["k"], len(CORPUS))` |
| Grounded answers still rejected | judge over-strict | relax "fully supported" wording, or raise starting `k` |
| `KeyError: 'tries'` | router didn't initialise counters | router must return `tries` and `k` |

---

## 6. Experiments (make it yours)

1. **Tune the loop.** Set `MAX_TRIES = 4` and start `k` at 1; ask a question the
   corpus barely covers. Log `k` and `grounded` per pass — does widening ever
   flip the verdict, or does it just burn tries?
2. **Add a relevance grade.** Fold Project 22's context grader in *before*
   `answer`, so the graph both grades retrieval *and* verifies grounding — a
   fuller Self-RAG.
3. **Force a hallucination.** Shrink the corpus to one unrelated sentence and ask
   the Everest question. Watch the grounding gate catch the unsupported answer
   and refuse to let it through.

## 7. Mastered when…
The system answers simple questions **without** retrieving and **blocks
ungrounded claims** on hard ones — looping to gather more evidence but always
terminating within `MAX_TRIES`. Next: **Project 24 (Multi-source agentic RAG)**
keeps the graph but adds *routing across sources* — vector docs, a SQL database
(text-to-SQL), and live web — picking the right one per question.
