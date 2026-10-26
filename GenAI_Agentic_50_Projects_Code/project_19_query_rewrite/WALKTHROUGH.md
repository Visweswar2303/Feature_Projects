# Project 19 — Query rewriting + HyDE · Deep Walkthrough

> The user's question is rarely the best *search query*. This project fixes bad
> recall two ways — rewrite the question into several clean queries (multi-query),
> and embed a drafted fake answer instead of the question (HyDE) — then compares
> both against plain retrieval on a tiny corpus.

---

## 1. The mental model

Vector search matches your query's embedding against document embeddings. But a
messy, multi-part human question sits *far* from any single document in that
space. Two cheap transformations pull it closer:

```
                      ┌─ rewrite → q1 ─┐
  question ──▶ LLM ───┼─ rewrite → q2 ─┼─▶ search each ─▶ merge+dedup  (multi-query)
                      └─ rewrite → q3 ─┘

  question ──▶ LLM drafts a FAKE answer ──▶ embed THAT ──▶ search       (HyDE)
```

The insight behind **HyDE**: documents look like *answers*, not *questions*. A
plausible hypothetical answer — even a slightly wrong one — lands nearer the real
passages than the question does, because it shares their vocabulary and shape.
**Multi-query** instead widens coverage: three angles on the question catch
chunks any one phrasing would miss. You keep the *union*, trading a little
precision for recall.

This project uses **faiss + sentence-transformers** for local embedding and
search — no vector-DB service, everything in memory.

---

## 2. Code walkthrough (block by block)

### Imports, model pins, corpus
```python
import anthropic
import faiss
import numpy as np
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"

CORPUS = [
    "The company reimburses economy flights; business class needs VP approval.",
    "Annual leave is 20 days; up to 5 unused days roll over to next year.",
    ...
]
```
- `MODEL` is the default course model (`claude-opus-5-5`); `EMBED_MODEL` is a
  small, fast local embedder (`all-MiniLM-L6-v2`, 384-dim) that runs on CPU.
- The corpus is six one-line HR policies — deliberately tiny so you can eyeball
  which chunk *should* match and confirm the transforms help.

### The structured-output schema
```python
class Queries(BaseModel):
    queries: list[str]
```
- A Pydantic model used as a **JSON schema** so the rewrite call returns a clean
  `list[str]`, not prose you'd have to parse by hand.

### The retriever: embed once, search many
```python
class Retriever:
    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        vecs = self.embedder.encode(CORPUS, normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(np.asarray(vecs, dtype="float32"))

    def search(self, text: str, k: int = 2) -> list[int]:
        q = self.embedder.encode([text], normalize_embeddings=True)
        _, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        return ids[0].tolist()
```
| Step | Why |
|------|-----|
| `normalize_embeddings=True` | unit vectors, so **inner product = cosine similarity** |
| `IndexFlatIP` | exact inner-product search — fine for a tiny corpus |
| `search` returns **ids**, not text | lets `main` dedup by id across many queries |

Embeddings are computed **once** at startup; every `search` only embeds the one
query string. `search` returns row indices into `CORPUS`.

### Multi-query rewrite
```python
def rewrite_queries(client, question: str) -> list[str]:
    resp = client.messages.create(
        model=MODEL, max_tokens=300,
        system="Rewrite the question into 3 diverse search queries. Keep them on-topic.",
        messages=[{"role": "user", "content": f"QUESTION: {question}\nReturn JSON queries[]."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Queries.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Queries.model_validate_json(raw).queries
```
- `output_config` with a `json_schema` **constrains** the model to emit JSON
  matching `Queries` — `model_validate_json` then gives you a typed object.
- "diverse" is the whole point: three *different* angles maximise the chance one
  lands near a chunk plain search missed.

### HyDE — embed a hypothetical answer
```python
def hyde(client, question: str) -> str:
    resp = client.messages.create(
        model=MODEL, max_tokens=150,
        system="Write a short, plausible 1-2 sentence ANSWER to the question "
               "(it's okay if you're unsure — we only use it for retrieval).",
        messages=[{"role": "user", "content": question}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")
```
- No schema here — we want free text. The system prompt explicitly **permits
  being wrong**: factual accuracy doesn't matter, only that the text looks like a
  document on the topic so its embedding lands near the real passages.

### The comparison loop
```python
plain = set(r.search(q))
print(f"\n   plain:       {sorted(plain)} -> {[CORPUS[i] for i in sorted(plain)]}")

multi = set()
for rq in rewrite_queries(client, q):
    multi.update(r.search(rq))
print(f"   multi-query: {sorted(multi)}")

h = hyde(client, q)
hyde_hits = set(r.search(h))
print(f"   HyDE answer: {h!r}")
print(f"   HyDE:        {sorted(hyde_hits)}")
print(f"   union multi+hyde: {sorted(multi | hyde_hits)}\n")
```
- Three strategies, same retriever, side by side. `set` + `update` is the
  **dedup**: the same chunk hit by two rewrites counts once.
- The final `multi | hyde_hits` is the union — in practice the widest, highest-
  recall set, which is what you'd feed a generator in a real pipeline.

---

## 3. Running it

```bash
cd project_19_query_rewrite
pip install -r requirements.txt       # anthropic, faiss-cpu, sentence-transformers, ...

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (open a new terminal after)

python main.py
```
First run downloads the `all-MiniLM-L6-v2` embedder (~90 MB). The rewrite and
HyDE calls **do** hit the Anthropic API, so a key is required here.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Wording and exact ids vary; the
> *shape* is what matters.

```
Compare plain vs multi-query vs HyDE retrieval. Ask a question, or 'quit'.
Try: 'can I fly business and how do I get paid back?'

you > can I fly business and how do I get paid back?

   plain:       [0] -> ['The company reimburses economy flights; business class needs VP approval.']
   multi-query: [0, 5]
   HyDE answer: 'Business class travel requires VP approval; submit receipts within 30 days to be reimbursed.'
   HyDE:        [0, 5]
   union multi+hyde: [0, 5]

you > quit
```

### What to notice
- The question has **two parts** (fly business? + get paid back?). Plain search
  anchors on one and returns only chunk 0.
- Multi-query and HyDE both recover chunk 5 (the 30-day receipts rule) — the part
  plain search dropped. That's the **recall gain** the project is about.
- The HyDE answer is a fabricated sentence; its *content* is never shown to a
  user — it exists only to be embedded.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key in env | export it or use a `.env` |
| First run hangs for a minute | downloading the embedder model | wait once; it's cached after |
| `ValidationError` on `queries` | model didn't emit schema-valid JSON | keep `output_config`; raise `max_tokens` if the list was truncated |
| Multi-query == plain (no gain) | rewrites too similar | push "diverse" harder in the system prompt, or ask for more queries |
| `AssertionError`/shape error from faiss | passed a 1-D array or wrong dtype | encode as a list `[text]` and cast `float32` (the code already does) |
| HyDE *hurts* recall | drafted answer went off-topic | shorten `max_tokens`, tell it to stay on the question's topic |

---

## 6. Experiments (make it yours)

1. **Measure, don't eyeball.** Hard-code the correct chunk ids for 5 questions,
   then print recall (fraction of gold chunks found) for plain vs multi vs HyDE.
   Which wins, and by how much?
2. **Vary the rewrite count.** Change "3 diverse search queries" to 1, then 6.
   Plot recall against query count — where do the gains flatten?
3. **Blend them.** Feed each rewritten query through HyDE *as well* (draft an
   answer per rewrite), union everything, and see whether combining beats either
   alone — and what it costs in extra API calls.

## 7. Mastered when…
You can show a **measured** recall gain from rewriting and/or HyDE on hard,
multi-part questions — and explain *why* embedding a hypothetical answer lands
nearer real documents than the raw question. Next: **Project 20** keeps the
query as-is but fixes *ranking* — fusing keyword (BM25) and vector search, then
re-ranking the shortlist with a cross-encoder.
