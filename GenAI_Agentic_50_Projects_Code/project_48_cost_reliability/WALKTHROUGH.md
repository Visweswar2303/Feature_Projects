# Project 48 — Cost & reliability engineering · Deep Walkthrough

> Make the agent cheap and resilient with four techniques stacked together:
> **prompt caching** of a stable prefix, a **semantic cache** that reuses answers
> for near-identical questions, a **cheap→strong cascade** that only escalates
> when the cheap model is unsure, and a **fallback** to the strong model on
> provider error.

---

## 1. The mental model

Every model call costs money and can fail. Production systems drive both down by
refusing to do expensive work twice and refusing to use the expensive model when
a cheap one suffices. Four layers, checked in order of increasing cost:

```
   question
      │
      ▼
   ┌───────────────────────────┐  (a) SEMANTIC CACHE
   │ embed q, cosine vs cache   │  ── sim ≥ 0.92 → return cached answer (NO API call)
   └─────────────┬─────────────┘
                 ▼ miss
   ┌───────────────────────────┐  (b) PROMPT CACHE + (c) CASCADE: cheap first
   │ ask_cheap(q)  [haiku]      │  system prefix cached (cache_control);
   │  returns {text, confident} │  cheap model self-reports confidence
   └─────────────┬─────────────┘
         confident│            │ not confident
                  ▼            ▼
           use cheap    ┌───────────────────────────┐  escalate
           answer       │ ask_strong(q)  [opus]      │
                        └───────────────────────────┘
                  │
   on cheap raising APIError:
                  ▼
   ┌───────────────────────────┐  (d) FALLBACK
   │ ask_strong(q) on error     │  provider hiccup → strong model saves the request
   └─────────────┬─────────────┘
                 ▼
            cache.put(q, answer)   (so the next near-identical q hits layer a)
```

Prompt caching (b) cuts the cost of *re-sending the same large prefix*; the
semantic cache (a) cuts the cost of *answering the same question again*; the
cascade (c) cuts the cost of *using the big model when the small one is enough*;
the fallback (d) buys reliability.

---

## 2. Code walkthrough (block by block)

### Config + the stable prefix
```python
CHEAP = "claude-haiku-5-5"
STRONG = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
CACHE_THRESHOLD = 0.92   # cosine sim above which we reuse a cached answer

client = anthropic.Anthropic()
embedder = SentenceTransformer(EMBED_MODEL)

# A large, stable context we cache so repeated calls don't re-pay for it.
STABLE_CONTEXT = ("You are a support assistant for WidgetPro. " * 50)
```
- A local sentence-transformer provides embeddings for the semantic cache (no API
  cost for similarity). `CACHE_THRESHOLD = 0.92` is the cosine-similarity bar —
  high enough that only near-duplicates reuse an answer.
- `STABLE_CONTEXT` is repeated 50× purely to make it **big enough to be worth
  caching** — prompt caching pays off when a large prefix is identical across
  calls.

### The structured confidence contract
```python
class Answer(BaseModel):
    text: str
    confident: bool   # the cheap model self-reports confidence
```
- The cascade needs a signal for "should I escalate?". We get it by making the
  cheap model return **structured output**: the answer *and* a boolean of whether
  it's confident. Pydantic both defines the schema and validates the reply.

### The semantic cache
```python
class SemanticCache:
    def __init__(self):
        self.qs, self.vecs, self.answers = [], [], []

    def get(self, q: str) -> str | None:
        if not self.qs:
            return None
        v = embedder.encode([q], normalize_embeddings=True)[0]
        sims = [float(v @ cached) for cached in self.vecs]
        best = int(np.argmax(sims))
        if sims[best] >= CACHE_THRESHOLD:
            print(f"   [cache HIT sim={sims[best]:.2f} -> reusing]")
            return self.answers[best]
        return None

    def put(self, q: str, a: str):
        self.qs.append(q)
        self.vecs.append(embedder.encode([q], normalize_embeddings=True)[0])
        self.answers.append(a)
```
- Each stored question keeps its normalized embedding. On `get`, embed the new
  question and take the **dot product** against every cached vector — because the
  vectors are normalized, dot product *is* cosine similarity. If the best match
  clears `CACHE_THRESHOLD`, return that answer with **no API call at all**. This
  is why "ask the same question twice" is instant the second time, and why a
  *reworded* version of a question can still hit.

### Prompt caching + the cheap model
```python
def ask_cheap(question: str) -> Answer:
    resp = client.messages.create(
        model=CHEAP, max_tokens=400,
        system=[{"type": "text", "text": STABLE_CONTEXT,
                 "cache_control": {"type": "ephemeral"}}],  # prompt caching
        messages=[{"role": "user",
                   "content": f"{question}\nReturn JSON: text, confident (bool)."}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Answer.model_json_schema()}},
    )
    u = resp.usage
    print(f"   [cheap] cache_read={getattr(u,'cache_read_input_tokens',0)} "
          f"in={u.input_tokens} out={u.output_tokens}")
    return Answer.model_validate_json(
        "".join(b.text for b in resp.content if b.type == "text"))
```
- **Prompt caching** is the `cache_control: {"type": "ephemeral"}` marker on the
  system block. The first call writes the big prefix to the provider's cache; the
  next call with the same prefix **reads** it instead of re-processing — you watch
  this via `cache_read_input_tokens` climbing on repeated calls.
- `output_config` with a JSON schema forces the model to return a shape matching
  `Answer`, so `confident` is a real boolean we can branch on, not prose we have
  to parse. `model_validate_json` turns the text block into a typed `Answer`.

### The cascade + fallback — the orchestration
```python
def answer(question: str, cache: SemanticCache) -> str:
    cached = cache.get(question)
    if cached is not None:
        return cached                         # (a) semantic cache hit

    try:
        cheap = ask_cheap(question)           # (c) cheap first
    except anthropic.APIError as e:
        print(f"   [cheap failed: {e} -> falling back to strong]")
        result = ask_strong(question)         # (d) fallback on provider error
        cache.put(question, result)
        return result

    if cheap.confident:
        print("   [cheap confident -> using it]")
        result = cheap.text
    else:
        print("   [cheap unsure -> escalating to strong]")
        result = ask_strong(question)         # (c) escalate only when unsure

    cache.put(question, result)
    return result
```
- **This function is the whole policy.** Order matters and mirrors cost: cache
  (free) → cheap model → strong model only if needed.
- The cascade: use `cheap.text` when `cheap.confident`; otherwise escalate to
  `ask_strong`. Most easy questions never touch opus.
- The fallback: if the cheap call *raises* `anthropic.APIError` (a provider
  hiccup), we don't fail the request — we retry on the strong model. Reliability
  through redundancy.
- Either way, `cache.put` stores the final answer, so the *next* near-identical
  question short-circuits at layer (a).

---

## 3. Running it

```bash
cd project_48_cost_reliability
pip install -r requirements.txt      # pulls sentence-transformers (first run downloads the model)

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```

Then at `you >`:
- Ask a question, then **ask the same (or reworded) question again** → semantic
  cache HIT, no API call.
- Ask something hard/ambiguous → watch it escalate to the strong model.
- Watch `cache_read` climb on repeated calls (prompt caching working).

---

## 4. Expected output (illustrative)

> Illustrative only — hand-written to show the *shape*. No live run was made (no
> API key here). Token counts, similarities, and wording vary.

```
Cost+reliability agent (caching + cascade + fallback).
Ask the SAME question twice to see the semantic cache hit.

you > What is the refund policy?
   [cheap] cache_read=0 in=312 out=48
   [cheap confident -> using it]

claude > WidgetPro offers a 30-day refund window on paid plans...

you > Can you explain quantum chromodynamics in depth?
   [cheap] cache_read=312 in=318 out=12
   [cheap unsure -> escalating to strong]

claude > Quantum chromodynamics (QCD) is the theory of the strong interaction...

you > what's the refund policy?
   [cache HIT sim=0.94 -> reusing]

claude > WidgetPro offers a 30-day refund window on paid plans...

you > quit
```

### What to notice
- **First call** `cache_read=0` (prompt cache cold); **second call**
  `cache_read=312` — the stable prefix was served from cache, so you paid for it
  once. That's prompt caching.
- The hard question flips `confident` false → `[cheap unsure -> escalating]`: opus
  only runs when haiku isn't sure. That's the cascade saving money on the easy one
  and spending it only where needed.
- The reworded refund question hits `sim=0.94 ≥ 0.92` → **cache HIT, no API call
  at all**. That's the semantic cache — note there's no `[cheap]` token line
  because the model was never called.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| First run stalls for a while | `sentence-transformers` downloading the embed model | expected once; it caches locally afterward |
| Semantic cache **never** hits | questions aren't similar enough, or `CACHE_THRESHOLD` too high | reword closer, or lower the `0.92` threshold |
| Cache hits on **unrelated** questions | threshold too low → false matches | raise `CACHE_THRESHOLD` toward 0.95+ |
| `cache_read` stays 0 on repeat calls | prefix changed between calls, or prefix too small to cache | keep `STABLE_CONTEXT` identical and large |
| Cascade always escalates to strong | cheap model reports `confident=false` too often | tune the prompt, or require JSON more strictly |
| `ValidationError` on `Answer` | model returned non-conforming JSON | keep `output_config` schema; retry or repair the parse |

---

## 6. Experiments (make it yours)

1. **Measure the savings.** Add a counter for cache hits, cheap-only, and
   escalations; print a per-session "% served without opus" so you can *prove* the
   cost cut.
2. **Add a circuit breaker.** After N consecutive `APIError`s on the cheap model,
   skip it entirely for a cooldown window and go straight to strong — the README's
   "simple circuit breaker" made real.
3. **Persist the semantic cache.** Pickle `qs/vecs/answers` to disk and reload on
   start, so the cache survives restarts instead of resetting each run.

## 7. Mastered when…
You cut cost with caching + routing while keeping quality, and the system survives
a simulated provider error — and you can explain which of the four layers saved
each call. Next: **Project 49** ships an agent behind a FastAPI streaming service
with a Dockerfile.
