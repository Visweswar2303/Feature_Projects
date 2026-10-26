# Project 24 — Multi-source agentic RAG · Deep Walkthrough

> Real enterprise questions don't all live in one place. Policy text sits in
> documents, metrics in a database, current facts on the web. This graph
> **routes** each question to the right source — vector docs, SQL (text-to-SQL),
> or live web — and answers from it, with a SELECT-only guard on the generated SQL.

---

## 1. The mental model

One retriever can't serve every question. "What is the refund policy?" is
*unstructured* (docs). "Which region had the most revenue?" is *structured* (SQL
over a table). "What's today's date in Tokyo?" is *live* (web). The agent's first
job is **source selection**, then it runs the matching retriever:

```
                     ┌─ 'docs' ─▶ docs_node  (vector search → answer) ─┐
  START ─▶ router ───┼─ 'sql'  ─▶ sql_node   (text-to-SQL → run → answer) ─┼─▶ END
          (LLM picks)└─ 'web'  ─▶ web_node   (web_search tool → answer) ─┘
```

Three ideas stack here:
- **Routing** as a LangGraph conditional edge — one of three nodes fires.
- **Text-to-SQL**: the model writes a query, you *execute* it against a real
  SQLite DB, then explain the rows. The model is a query *writer*, not the data
  store.
- **Tool-as-retriever**: the web search tool is just another source, peered with
  vectors and SQL.

The danger is text-to-SQL on untrusted input (injection), so the SQL node
enforces **SELECT-only** and uses an in-memory DB. Built with **langgraph** +
**faiss + sentence-transformers**, plus stdlib **sqlite3**.

---

## 2. Code walkthrough (block by block)

### Sources: docs index, web tool, SQLite DB
```python
DOCS = [
    "Our refund policy allows returns within 30 days with a receipt.",
    "Premium support includes a dedicated account manager and 1h SLA.",
]
WEB_TOOLS = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 3}]

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)
_vecs = embedder.encode(DOCS, normalize_embeddings=True)
_index = faiss.IndexFlatIP(_vecs.shape[1])
_index.add(np.asarray(_vecs, dtype="float32"))

def make_db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.executescript(
        "CREATE TABLE sales(region TEXT, quarter TEXT, revenue INTEGER);"
        "INSERT INTO sales VALUES "
        "('EMEA','Q1',120),('EMEA','Q2',150),('APAC','Q1',90),('APAC','Q2',110);"
    )
    con.commit()
    return con

DB = make_db()
```
- Three live sources set up at import: a FAISS doc index, the web search tool
  spec, and an **in-memory** SQLite `sales` table. `:memory:` means no file on
  disk — a safe sandbox, and nothing the model writes can persist.
- `check_same_thread=False` lets the single connection be reused across the
  graph's calls.

### Schemas and state
```python
class Route(BaseModel):
    source: str  # 'docs' | 'sql' | 'web'

class SQL(BaseModel):
    query: str

class State(TypedDict):
    question: str
    source: str
    answer: str
```
- `Route` constrains the router's output to a single `source` string; `SQL`
  constrains the text-to-SQL node to emit just a query. Two separate
  structured-output contracts for two separate LLM jobs.

### Node: router (source selection)
```python
def router(state: State) -> dict:
    resp = client.messages.create(
        model=MODEL, max_tokens=80,
        system=("Route the question to ONE source. 'sql' for numbers/metrics "
                "(sales revenue by region/quarter), 'docs' for policy/support "
                "questions, 'web' for current external info. JSON: source."),
        messages=[{"role": "user", "content": state["question"]}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Route.model_json_schema()}},
    )
    src = Route.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).source
    print(f"   [route] {src}")
    return {"source": src}
```
- The system prompt teaches the router what each source is *for* — tying "sql" to
  the actual `sales` table's shape so routing matches the data that exists.

### Node: docs_node (vector RAG)
```python
def docs_node(state: State) -> dict:
    q = embedder.encode([state["question"]], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(q, dtype="float32"), 2)
    ctx = "\n".join(DOCS[i] for i in ids[0])
    resp = client.messages.create(
        model=MODEL, max_tokens=400, system="Answer from the context only.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {state['question']}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}
```
- Ordinary grounded RAG — identical in spirit to earlier projects, now just one
  branch of three.

### Node: sql_node (text-to-SQL with a SELECT-only guard)
```python
def sql_node(state: State) -> dict:
    schema = "TABLE sales(region TEXT, quarter TEXT, revenue INTEGER)"
    resp = client.messages.create(
        model=MODEL, max_tokens=150,
        system=f"Write ONE read-only SQLite SELECT for the question. Schema: {schema}. "
               "JSON: query.",
        messages=[{"role": "user", "content": state["question"]}],
        output_config={"format": {"type": "json_schema",
                                  "schema": SQL.model_json_schema()}},
    )
    sql = SQL.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).query
    print(f"   [sql] {sql}")
    # Safety: only allow SELECT. Never run model-written writes.
    if not sql.strip().lower().startswith("select"):
        return {"answer": "Refused: only read-only SELECT queries are allowed."}
    try:
        rows = DB.execute(sql).fetchall()
    except Exception as e:
        return {"answer": f"SQL error: {e}"}
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        system="Answer the question in words using the SQL result rows.",
        messages=[{"role": "user",
                   "content": f"Q: {state['question']}\nSQL: {sql}\nROWS: {rows}"}],
    )
    return {"answer": "".join(b.text for b in resp.content if b.type == "text")}
```
This node is the heart of the project. The flow is **three steps**:

| Step | Code | Why |
|------|------|-----|
| 1. Write | model emits `query` constrained to the `sales` schema | the model knows the columns, so queries are valid |
| 2. **Guard** | reject anything not starting with `select` | **never execute model-written writes** — the injection defence |
| 3. Run + explain | `DB.execute(sql).fetchall()`, then the model narrates the rows | the model turns raw tuples into a sentence |

The guard plus `try/except` means a malformed or malicious query degrades to a
refusal or an error message, never a mutation. Pair with an in-memory DB (here)
and, in production, a read-only DB role — defence in depth.

### Node: web_node (tool-as-retriever, pause_turn loop)
```python
def web_node(state: State) -> dict:
    messages = [{"role": "user", "content": state["question"]}]
    while True:
        resp = client.messages.create(
            model=MODEL, max_tokens=800,
            system="Use web_search, then answer with a Sources list.",
            tools=WEB_TOOLS, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "pause_turn":
            continue
        return {"answer": "".join(b.text for b in resp.content if b.type == "text")}
```
- Same `pause_turn` loop as Project 22: re-invoke until the server-side web
  search finishes, then return the final answer with sources.

### Routing + assembly
```python
def pick(state: State) -> str:
    return {"docs": "docs_node", "sql": "sql_node", "web": "web_node"}.get(
        state["source"], "docs_node")

def build_graph():
    g = StateGraph(State)
    g.add_node("router", router)
    g.add_node("docs_node", docs_node)
    g.add_node("sql_node", sql_node)
    g.add_node("web_node", web_node)
    g.add_edge(START, "router")
    g.add_conditional_edges("router", pick,
                            {"docs_node": "docs_node", "sql_node": "sql_node",
                             "web_node": "web_node"})
    for n in ("docs_node", "sql_node", "web_node"):
        g.add_edge(n, END)
    return g.compile()
```
- `pick` maps the router's `source` string to a node, with a **`.get(..., "docs_node")`
  default** — an unexpected source value falls back to docs rather than crashing.
- A clean fan-out/fan-in: one router branches to three leaves, each going to
  `END`. No cycles here (contrast Project 23).

---

## 3. Running it

```bash
cd project_24_multisource_rag
pip install -r requirements.txt       # langgraph, anthropic, faiss-cpu, sentence-transformers
# sqlite3 is in the Python standard library — nothing extra to install

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
A key is required — routing, SQL writing/narrating, docs answering, and web
search are all API calls. First run downloads the embedder.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The `[route]`/`[sql]` lines are node
> traces; answer wording varies.

```
Multi-source agentic RAG (docs / SQL / web). Ask, or 'quit'.
SQL:  'Which region had the most total revenue?'
Docs: 'What is the refund policy?'
Web:  'What is today's date in Tokyo?'

you > Which region had the most total revenue?
   [route] sql
   [sql] SELECT region, SUM(revenue) AS total FROM sales GROUP BY region ORDER BY total DESC LIMIT 1;

claude > EMEA had the highest total revenue, at 270 across Q1 and Q2.

you > What is the refund policy?
   [route] docs

claude > Returns are allowed within 30 days, provided you have a receipt.

you > quit
```

### What to notice
- The router sent the metrics question to **sql** and the policy question to
  **docs** — correct source selection is the whole game.
- The generated SQL is a real aggregate (`SUM ... GROUP BY ... ORDER BY ...
  LIMIT 1`); it starts with `SELECT`, so the guard lets it run. EMEA's 120+150=270
  beats APAC's 90+110=200 — the numbers come from the DB, not the model's memory.
- A **write** query (e.g. the model emitting `DROP TABLE`) would hit the guard and
  return `"Refused: only read-only SELECT queries are allowed."` instead of
  executing.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key | export it or use a `.env` |
| Metrics question routed to `docs`/`web` | router prompt vague | tie 'sql' explicitly to the table's columns (the prompt does) |
| `SQL error: no such column` | model guessed a wrong column | pass the exact schema in the system prompt; keep the `try/except` |
| "Refused: only read-only SELECT" on a valid read | query wrapped in whitespace/CTE | the guard checks `startswith("select")` after `strip()`; adjust if you allow CTEs |
| `sqlite3.ProgrammingError` about threads | connection reused across threads | keep `check_same_thread=False` |
| Web node never returns | ignored `pause_turn` | keep the `while True` + `continue` loop |

---

## 6. Experiments (make it yours)

1. **Harden the SQL guard.** Add checks that reject multiple statements (a `;`
   mid-query) and the keywords `insert/update/delete/drop/attach`. Try to get a
   write past it — then close the gap.
2. **Add a fourth source.** Wire in a calculator or a CSV reader as a new node,
   extend `Route`'s allowed values, and update `pick`. Watch the router learn it.
3. **Multi-hop.** Make a node that calls two sources (SQL for a number, docs for
   a policy) and fuses them, so one question draws on both — the README's
   "numbers from SQL and reasons from docs" goal.

## 7. Mastered when…
A mixed question is routed to the correct source, SQL is written *and executed*
against the real table with the SELECT-only guard holding, and you can explain
why text-to-SQL on untrusted input needs that guard plus a read-only role. **This
closes Tier 3 — you can route, retrieve, correct, verify, and now span structured
+ unstructured + live data.** Next: **Project 25 (GraphRAG)** swaps vector
similarity for a *knowledge graph*, answering multi-hop relationship questions by
traversing (entity → relation → entity) triples.
