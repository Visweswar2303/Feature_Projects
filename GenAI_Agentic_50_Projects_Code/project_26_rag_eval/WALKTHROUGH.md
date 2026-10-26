# Project 26 — RAG evaluation harness · Deep Walkthrough

> "It feels good" is not a metric. This project scores RAG pipelines objectively
> on **faithfulness**, **answer relevance**, and **context precision** using an
> **LLM-as-judge** (the idea behind RAGAS), then compares two variants (k=1 vs
> k=3) on a scorecard — so you pick the winner by data, not vibes.

---

## 1. The mental model

Every earlier Tier-3 project *built* a retriever. This one *grades* them. You
can't improve what you don't measure, and "the answers look right" hides
confident hallucination. Three complementary metrics catch different failures:

```
  For each (question, gold truth) in the eval set:
        retrieve(k) ─▶ context ─▶ answer
             │            │          │
             │            └────┐     │
             ▼                 ▼     ▼
   ┌─────────────────┐  ┌────────────────┐  ┌──────────────────────┐
   │ context         │  │ faithfulness   │  │ answer_relevance     │
   │ precision       │  │ answer vs      │  │ answer vs question   │
   │ chunks vs Q     │  │ context        │  │                      │
   └─────────────────┘  └────────────────┘  └──────────────────────┘
         LLM judge scores each 1–5 → average over the eval set → scorecard
```

| Metric | Asks | Catches |
|--------|------|---------|
| **faithfulness** | is the answer supported by the retrieved context? | hallucination |
| **answer_relevance** | does the answer address the question? | evasive / off-topic answers |
| **context_precision** | were the retrieved chunks relevant? | a bad retriever dragging in noise |

The two read as a pair the README stresses: **high relevance + low faithfulness =
a confident, fluent answer that the evidence doesn't back.** This uses **faiss +
sentence-transformers** for retrieval and the course model as the grader.

---

## 2. Code walkthrough (block by block)

### Corpus, gold eval set, index
```python
CORPUS = [
    "Photosynthesis converts light energy into chemical energy in plants.",
    "Chlorophyll absorbs mostly red and blue light, reflecting green.",
    "The Calvin cycle fixes CO2 into sugars using ATP and NADPH.",
    "Cellular respiration releases energy from glucose in mitochondria.",
]

EVAL = [
    {"q": "What does photosynthesis convert light energy into?", "truth": "chemical energy"},
    {"q": "Why do plants look green?", "truth": "chlorophyll reflects green light"},
    {"q": "Where does cellular respiration happen?", "truth": "in the mitochondria"},
]
```
- `EVAL` is a **tiny gold set**: questions paired with known-correct answers.
  Building this set *by hand* is the real work of evaluation — the harness is only
  as honest as its gold data.

### The judge's score schema
```python
class Score(BaseModel):
    score: int        # 1-5
    reason: str
```
- Structured output again: an integer `score` plus a `reason`. The reason isn't
  aggregated, but asking for it makes the judge *justify* its number, which tends
  to produce more consistent scoring.

### Retrieve and answer
```python
def retrieve(q: str, k: int) -> list[str]:
    v = embedder.encode([q], normalize_embeddings=True)
    _, ids = _index.search(np.asarray(v, dtype="float32"), min(k, len(CORPUS)))
    return [CORPUS[i] for i in ids[0]]

def rag_answer(q: str, k: int) -> tuple[str, list[str]]:
    ctx_list = retrieve(q, k)
    ctx = "\n".join(ctx_list)
    resp = client.messages.create(
        model=MODEL, max_tokens=300, system="Answer using ONLY the context.",
        messages=[{"role": "user", "content": f"CONTEXT:\n{ctx}\n\nQ: {q}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text"), ctx_list
```
- `k` is the knob under test — the single parameter the two pipelines differ on.
- `rag_answer` returns **both** the answer *and* the context list, because the
  judges need to score the answer *against that context* — you can't measure
  faithfulness or precision without the retrieved chunks in hand.

### The LLM-as-judge
```python
def judge(dimension: str, prompt: str) -> int:
    resp = client.messages.create(
        model=MODEL, max_tokens=200,
        system=(f"You are an impartial grader for '{dimension}'. "
                "Score 1 (poor) to 5 (excellent). JSON: score, reason."),
        messages=[{"role": "user", "content": prompt}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Score.model_json_schema()}},
    )
    return Score.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text")).score
```
- **One generic judge, parameterised by `dimension`** — the same function grades
  all three metrics, the only difference being the dimension name in the system
  prompt and the content of `prompt`. Clean, and easy to add a fourth metric.
- Constraining to a `1–5` integer makes scores **averageable** across the eval
  set. (This is the hand-rolled version of what the `ragas` library automates.)

### Scoring a whole pipeline
```python
def evaluate_pipeline(name: str, k: int) -> dict:
    faith = rel = prec = 0
    for row in EVAL:
        ans, ctx_list = rag_answer(row["q"], k)
        ctx = "\n".join(ctx_list)
        faith += judge("faithfulness",
                       f"CONTEXT:\n{ctx}\n\nANSWER:\n{ans}\n\n"
                       "Is the answer fully supported by the context?")
        rel += judge("answer_relevance",
                     f"QUESTION: {row['q']}\nANSWER: {ans}\n\n"
                     "Does the answer directly address the question?")
        prec += judge("context_precision",
                      f"QUESTION: {row['q']}\nRETRIEVED:\n{ctx}\n\n"
                      "How relevant are the retrieved chunks to the question?")
    n = len(EVAL)
    return {"pipeline": name, "faithfulness": faith / n,
            "relevance": rel / n, "precision": prec / n}
```
Note *what each judge sees* — the inputs are the metric's definition:

| Metric | Judge is shown | |
|--------|----------------|---|
| faithfulness | **context + answer** | answer grounded in context? |
| answer_relevance | **question + answer** | answer on-topic? (context irrelevant here) |
| context_precision | **question + retrieved chunks** | chunks relevant? (answer irrelevant here) |

Scores are summed over the eval rows and **divided by `n`** — the pipeline's
average per metric. That one pass costs `len(EVAL) × 3` judge calls on top of the
answer calls, so evaluation is API-heavy by nature.

### Comparing variants and reading the scorecard
```python
results = [evaluate_pipeline("k=1 (narrow)", 1),
           evaluate_pipeline("k=3 (broad)", 3)]

print(f"{'pipeline':<16}{'faithful':<11}{'relevance':<12}{'precision':<11}")
print("-" * 50)
for r in results:
    print(f"{r['pipeline']:<16}{r['faithfulness']:<11.2f}"
          f"{r['relevance']:<12.2f}{r['precision']:<11.2f}")
print("\nPick the winner by DATA, not vibes. Read faithfulness AND relevance "
      "together — high relevance with low faithfulness means confident hallucination.")
```
- Two pipelines, identical except for `k`: **k=1 (narrow)** retrieves one chunk,
  **k=3 (broad)** retrieves three. The scorecard makes the trade-off visible.
- The classic tension: a **broad** `k` tends to help *faithfulness* (more
  evidence to support the claim) but can hurt *precision* (more off-topic chunks
  dragged in). The numbers, not intuition, decide.

---

## 3. Running it

```bash
cd project_26_rag_eval
pip install -r requirements.txt       # anthropic, faiss-cpu, sentence-transformers, pydantic

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
A key is required — both the answers and every judge call hit the API. This is
**not** an interactive REPL: it runs the full evaluation once and prints the
scorecard. First run downloads the embedder.

**Optional RAGAS exercise:** `requirements.txt` has `ragas` and `datasets`
commented out. Uncomment them, `pip install -r requirements.txt` again, and
rebuild the scoring with the `ragas` library's metrics, then compare its numbers
to this hand-rolled judge (see the README's "Exercise: swap in RAGAS").

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Exact scores vary with the judge; the
> *shape* of the scorecard and how to read it is the point.

```
Scoring two RAG variants (k=1 narrow vs k=3 broad)...

pipeline        faithful   relevance   precision
--------------------------------------------------
k=1 (narrow)    4.67       4.33        4.67
k=3 (broad)     5.00       4.67        3.67

Pick the winner by DATA, not vibes. Read faithfulness AND relevance together —
high relevance with low faithfulness means confident hallucination.
```

### What to notice
- **k=3 scores higher on faithfulness** (5.00 vs 4.67) — more retrieved context
  gave the model the evidence to fully support its answers.
- **k=3 scores lower on precision** (3.67 vs 4.67) — pulling three chunks dragged
  in off-topic ones on questions a single chunk answered. This is the
  recall/precision trade the scorecard exposes.
- There's **no single winner** — the right `k` depends on whether you weight
  hallucination-avoidance (faithfulness) or lean retrieval (precision) more. The
  harness gives you the numbers to make that call deliberately.
- Watch for the danger case: a row with **high relevance but low faithfulness** —
  a fluent answer the context doesn't back. That's the pattern the closing note
  warns about.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key | export it or use a `.env` |
| Scores swing run-to-run | LLM-judge variance on a 3-row eval set | enlarge `EVAL`; average more rows; keep the `reason` to steady scoring |
| Every metric scores 5 | eval too easy / corpus trivially covers it | add harder questions and distractor chunks so the metrics can discriminate |
| `ValidationError` from a judge | output not schema-valid JSON | keep `output_config`; raise `max_tokens` if the reason truncated the JSON |
| High relevance, low faithfulness | confident hallucination | this is the signal to *investigate*, not a bug — tighten the answer prompt / retrieval |
| Runs slowly / costs add up | `len(EVAL) × 3` judge calls per pipeline | use a cheaper grader (e.g. `claude-haiku-5-5`) for the judge during iteration |

---

## 6. Experiments (make it yours)

1. **Grow the eval set.** Add 7 more (question, truth) rows including a couple the
   corpus *can't* answer. Watch faithfulness drop where the model should abstain —
   and see whether it does.
2. **Add a third pipeline.** Evaluate `k=2`, or swap in Project 20's hybrid+rerank
   retriever as a pipeline, and rank all three on the same scorecard. Let the data
   pick your Tier-3 retriever.
3. **Cheaper judge, same verdict?** Switch the `judge` call's model to
   `claude-haiku-5-5` and re-run. Do the *rankings* hold even if absolute scores
   shift? That tells you how much judge strength matters.

## 7. Mastered when…
You can rank your Tier-3 pipelines with real metrics and **justify the choice
with the scorecard** — reading faithfulness and relevance together to spot
confident hallucination. **You now evaluate, not guess** — the discipline that
underpins every multi-agent tier ahead and Project 45. Next: Tier 4 builds on the
graph thinking from Projects 22–24 and the measurement discipline from here.
