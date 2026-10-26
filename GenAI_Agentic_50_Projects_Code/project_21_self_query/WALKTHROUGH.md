# Project 21 — Self-querying / metadata-filtered retrieval · Deep Walkthrough

> Some constraints aren't semantic. "What did Smith write about retrieval in
> 2023?" needs an *exact* author and year filter, not fuzzy similarity. Here the
> model translates the natural question into a **structured filter + a semantic
> query**, so retrieval respects metadata — and falls back gracefully when the
> filter matches nothing.

---

## 1. The mental model

A plain vector search treats the whole question as one blob of meaning. But parts
of a question are **hard constraints** (year == 2023, author == "Smith") and
parts are **soft intent** ("about retrieval"). Mixing them into one embedding
blurs both.

Self-querying splits them:

```
  "What did Smith write about retrieval in 2023?"
            │
            ▼   LLM → structured output (constrained to a schema)
  SearchQuery(semantic_query="retrieval", author="Smith", year=2023, topic=None)
            │
            ▼
  filter DOCS on metadata ──▶ vector-rank the survivors by semantic_query ──▶ top-k
            │
            └─ (no survivors?) ──▶ drop filter, rank all docs  (graceful fallback)
```

The model is **constrained to a known schema** — optional fields default to
`None`, meaning "no constraint on this field." It can't invent a filter field or
a value outside the allowed set. This project uses **faiss +
sentence-transformers** for the semantic step and a plain Python filter for the
metadata step.

---

## 2. Code walkthrough (block by block)

### Docs carry metadata
```python
DOCS = [
    {"text": "Vector databases index embeddings for similarity search.", "year": 2023, "author": "Lee", "topic": "retrieval"},
    {"text": "Transformers use self-attention to model sequences.",       "year": 2021, "author": "Smith", "topic": "models"},
    {"text": "RAG grounds LLM answers in retrieved documents.",           "year": 2023, "author": "Smith", "topic": "retrieval"},
    ...
]
```
- Unlike earlier projects where a chunk was just a string, each doc is a **dict**
  with `year`, `author`, `topic` alongside `text`. Metadata is a first-class part
  of the index now.

### The filter schema — optional means "no constraint"
```python
class SearchQuery(BaseModel):
    semantic_query: str
    year: Optional[int] = None
    author: Optional[str] = None
    topic: Optional[str] = None
```
- `semantic_query` is always required (there's always *something* to rank by).
- The three `Optional[...] = None` fields are the filters. **`None` is the
  signal for "the user didn't constrain this,"** which the retriever reads
  directly. This design is what makes partial filters natural.

### Parsing NL → structured query
```python
def parse(self, question: str) -> SearchQuery:
    schema_hint = (
        "Fields: semantic_query (str), year (int|null), author "
        "('Lee'|'Smith'|'Gupta'|null), topic "
        "('retrieval'|'models'|'training'|null). "
        "Only set a filter the user clearly asked for; else leave it null."
    )
    resp = self.client.messages.create(
        model=MODEL, max_tokens=200,
        system=f"Translate the question into a structured search query. {schema_hint}",
        messages=[{"role": "user", "content": question}],
        output_config={"format": {"type": "json_schema",
                                  "schema": SearchQuery.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return SearchQuery.model_validate_json(raw)
```
- `output_config` with `SearchQuery.model_json_schema()` **forces** the model's
  output to match the schema — no free-text parsing, no invented fields.
- The `schema_hint` does double duty: it **enumerates the legal values**
  ('Lee'|'Smith'|'Gupta') so the model can't hallucinate an author, and the rule
  *"Only set a filter the user clearly asked for; else leave it null"* keeps it
  from over-constraining a vague question.

### Retrieval: filter first, then rank
```python
def retrieve(self, sq: SearchQuery, k: int = 3) -> list[dict]:
    candidates = [
        (i, d) for i, d in enumerate(DOCS)
        if (sq.year   is None or d["year"]   == sq.year)
        and (sq.author is None or d["author"] == sq.author)
        and (sq.topic  is None or d["topic"]  == sq.topic)
    ]
    if not candidates:
        print("   [no docs matched the filter — falling back to unfiltered]")
        candidates = list(enumerate(DOCS))

    qv = self.embedder.encode([sq.semantic_query], normalize_embeddings=True)[0]
    scored = sorted(
        candidates,
        key=lambda pair: -float(
            self.embedder.encode([pair[1]["text"]], normalize_embeddings=True)[0] @ qv
        ),
    )
    return [d for _, d in scored[:k]]
```
| Stage | Behaviour |
|-------|-----------|
| **Filter** | `None or ... ==` → a null field matches everything; a set field is an exact match |
| **Fallback** | empty candidate set → print a notice and search *all* docs rather than return nothing |
| **Rank** | cosine of `semantic_query` against each survivor, `-float(...)` for descending |

The ordering matters: **metadata filter first, vector rank second.** Filtering
shrinks the candidate set to the right *scope*; the embedding then orders within
that scope. (Note the FAISS index is built in `__init__`, but because filtering
produces an arbitrary subset, ranking here re-encodes the survivors directly
rather than querying the prebuilt index — simple and correct for a tiny corpus.)

### The loop
```python
sq = r.parse(q)
print(f"\n   parsed filter: {sq.model_dump()}")
for d in r.retrieve(sq):
    print(f"     - [{d['author']} {d['year']} {d['topic']}] {d['text']}")
```
- Printing `sq.model_dump()` makes the *parse* visible — you see exactly which
  constraints the model extracted before any retrieval happens. This is the
  debugging surface of a self-query system.

---

## 3. Running it

```bash
cd project_21_self_query
pip install -r requirements.txt       # anthropic, faiss-cpu, sentence-transformers, pydantic, ...

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
The parse step is an Anthropic API call, so a key is required. First run also
downloads the `all-MiniLM-L6-v2` embedder.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The parsed filter and ordering vary;
> the behaviour is the point.

```
Self-query retrieval. Ask with implicit filters, or 'quit'.
Try: 'What did Smith write about retrieval in 2023?'

you > What did Smith write about retrieval in 2023?

   parsed filter: {'semantic_query': 'retrieval', 'year': 2023, 'author': 'Smith', 'topic': 'retrieval'}
     - [Smith 2023 retrieval] RAG grounds LLM answers in retrieved documents.

you > anything from 2019?

   parsed filter: {'semantic_query': 'anything', 'year': 2019, 'author': None, 'topic': None}
   [no docs matched the filter — falling back to unfiltered]
     - [Gupta 2024 retrieval] Reranking with cross-encoders boosts precision.
     - [Lee 2023 retrieval] Vector databases index embeddings for similarity search.
     - [Smith 2023 retrieval] RAG grounds LLM answers in retrieved documents.

you > quit
```

### What to notice
- The first query parsed **three** constraints and returned exactly the one doc
  that satisfies all of them — scoped retrieval, not fuzzy matching.
- The second asked for a year with **no matching docs**. Rather than return an
  empty list, the retriever printed the fallback notice and degraded to an
  unfiltered semantic search. Graceful degradation beats a dead end.
- An unconstrained field shows as `None` in the parsed filter and matches every
  doc — confirming the "only set what the user asked for" rule worked.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key in env | export it or use a `.env` |
| Model sets a filter the user never mentioned | prompt too eager | reinforce "only set a filter the user clearly asked for; else null" |
| `ValidationError` on parse | output not schema-valid | keep `output_config`; raise `max_tokens` if JSON was cut off |
| Author filter never matches | model emitted a value outside the legal set | list the allowed values in the schema hint (the code does) and pin casing |
| Every query falls back to unfiltered | metadata values don't match doc casing | normalise both sides, or constrain the model to exact literals |
| Right scope, wrong order | `semantic_query` too generic ("anything") | nudge the model to put the *topic words* in `semantic_query` |

---

## 6. Experiments (make it yours)

1. **Add a range filter.** Extend the schema with `year_gte`/`year_lte` and
   handle them in the candidate comprehension, then ask "papers since 2023."
2. **Break the fallback on purpose.** Ask for `author="Nobody"`; confirm the
   notice prints and you still get semantically ranked results instead of `[]`.
3. **Pre-filter the FAISS index.** Right now survivors are re-encoded each query.
   Store per-doc ids, build a filtered sub-index (or mask the search), and compare
   latency as you scale the corpus from 5 docs to 500.

## 7. Mastered when…
Metadata-constrained questions return correctly *scoped* results, the model never
invents a filter field or value, and an impossible filter degrades gracefully to
unfiltered search. Next: **Project 22** turns retrieval into a control-flow graph
— your **first LangGraph** — that *grades* whether retrieved chunks are relevant
and self-corrects to web search when they're not.
