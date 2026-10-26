# Project 15 — Persistent Long-Term Memory · Deep Walkthrough

> An agent whose memory **survives restarts**. Salient facts are embedded and
> stored on disk (a FAISS index + a JSON sidecar). Each turn, the most relevant
> memories are retrieved and injected into the system prompt. This fuses Tier 1
> retrieval with agents.

---

## 1. The mental model

Conversation history (Project 2) is *short-term* memory — it dies when the process
exits. *Long-term* memory is **retrieval over past facts**: embed what matters,
persist it, and at query time pull back only the relevant pieces into context.

```
   you say something
        │
   ┌────▼─────────────────────────┐        ┌───────────────────────┐
   │ recall(query): embed + search│◀──────▶│ FAISS index (.faiss)  │
   │ top-K, score > threshold     │        │ + facts JSON sidecar  │ ◀ survives restart
   └────┬─────────────────────────┘        └───────────────────────┘
        │ inject recalled facts into SYSTEM prompt
        ▼
   model answers; if durable info shared ──▶ remember() tool ──▶ embed + add + save
```

Two distinct operations:
- **recall** (read): embed the query, find the closest stored facts, filter by a
  relevance threshold so junk doesn't flood the prompt.
- **remember** (write): a *tool* the model calls when the user shares something
  durable — the model decides what's worth keeping.

---

## 2. Code walkthrough (block by block)

### Config and on-disk paths
```python
MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
STORE_DIR = Path(__file__).parent / "memory_store"
STORE_DIR.mkdir(exist_ok=True)
INDEX_PATH = STORE_DIR / "memories.faiss"
META_PATH = STORE_DIR / "memories.json"
TOP_K = 3
```
- `all-MiniLM-L6-v2` is a small local sentence-embedding model (from Tier 1) — no
  API call to embed.
- Two files persist the memory: the **FAISS index** (the vectors) and a **JSON
  sidecar** (the human-readable facts, aligned by position). Both are needed to
  reconstruct state.

### The MemoryStore — load or start fresh
```python
class MemoryStore:
    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        self.dim = self.embedder.get_sentence_embedding_dimension()
        if INDEX_PATH.exists() and META_PATH.exists():
            self.index = faiss.read_index(str(INDEX_PATH))
            self.facts = json.loads(META_PATH.read_text(encoding="utf-8"))
            print(f"   [loaded {len(self.facts)} memories from disk]")
        else:
            self.index = faiss.IndexFlatIP(self.dim)
            self.facts = []
```
- On startup it **reloads from disk** if the files exist — this is what makes
  memory survive restarts (the headline feature). Otherwise it starts empty.
- `IndexFlatIP` is inner-product search; paired with normalized embeddings it is
  cosine similarity.

### Persisting, remembering, recalling
```python
    def _save(self):
        faiss.write_index(self.index, str(INDEX_PATH))
        META_PATH.write_text(json.dumps(self.facts), encoding="utf-8")

    def remember(self, fact: str):
        vec = self.embedder.encode([fact], normalize_embeddings=True)
        self.index.add(np.asarray(vec, dtype="float32"))
        self.facts.append(fact)
        self._save()
        print(f"   [remembered] {fact}")

    def recall(self, query: str, k: int = TOP_K) -> list[str]:
        if not self.facts:
            return []
        q = self.embedder.encode([query], normalize_embeddings=True)
        k = min(k, len(self.facts))
        scores, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        return [self.facts[i] for i, s in zip(ids[0], scores[0]) if s > 0.25]
```
- `remember` embeds the fact, adds the vector **and** the text (kept in the same
  order), then **saves immediately** — crash-safe. `normalize_embeddings=True` is
  what makes the inner product equal cosine similarity.
- `recall` embeds the query, pulls the top-`k`, then applies a **relevance
  threshold** `s > 0.25`. The threshold is the design point from the README: it
  keeps weakly-related memories out of the prompt so context stays clean.

### The `remember` tool — the model chooses what to keep
```python
REMEMBER_TOOL = [{
    "name": "remember",
    "description": "Store a durable fact about the user for future conversations. "
                   "Use ONLY for lasting info (preferences, names, goals), not chit-chat.",
    "input_schema": {"type": "object",
                     "properties": {"fact": {"type": "string"}},
                     "required": ["fact"]},
}]
```

| Field | Role |
|-------|------|
| `name` | `remember`, dispatched in the chat loop |
| `description` | tells the model **when** to persist — durable info only, not chatter |
| `input_schema.fact` | the single string to embed and store |

- Making this a *tool* (not an automatic "save everything") means the model
  exercises judgment about what's worth remembering — the write side of memory.

### The chat turn — recall in, remember out
```python
def chat(client, store, user_text: str) -> str:
    recalled = store.recall(user_text)
    mem_block = "\n".join(f"- {m}" for m in recalled) or "(none yet)"
    system = (
        "You are an assistant with long-term memory.\n"
        f"KNOWN FACTS ABOUT THE USER:\n{mem_block}\n"
        "Use them when relevant. Call `remember` when the user shares durable info."
    )
    messages = [{"role": "user", "content": user_text}]
    for _ in range(4):
        resp = client.messages.create(
            model=MODEL, max_tokens=800, system=system,
            tools=REMEMBER_TOOL, messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                store.remember(b.input["fact"])
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": "stored"})
        messages.append({"role": "user", "content": results})
    return "[stopped]"
```
- **Recall happens first**, and the recalled facts are baked into the `system`
  prompt for this turn — retrieval-augmented *memory*. Different queries surface
  different memories because the system prompt is rebuilt each turn.
- The rest is the familiar bounded tool loop; the only tool is `remember`, which
  writes straight through `MemoryStore` and returns `"stored"`.

---

## 3. Running it

```bash
cd project_15_longterm_memory
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
`requirements.txt` pulls `sentence-transformers`, `faiss-cpu`, and `numpy`. The
**first run downloads the embedding model** (slow once, then cached). To see the
headline feature: tell it a fact, `quit`, **re-run**, and ask something that
needs the fact. Delete `memory_store/` to reset.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Two sessions are shown to demonstrate
> persistence across a restart; scores and wording will differ.

```
# ── First run ──────────────────────────────────────────────
Agent with persistent memory. Tell it facts, quit, re-run, and ask again.

you > I'm allergic to peanuts and I love jazz.

   [remembered] User is allergic to peanuts.
   [remembered] User loves jazz.

claude > Got it — I'll keep your peanut allergy and love of jazz in mind.

you > quit

# ── Second run (process restarted) ─────────────────────────
   [loaded 2 memories from disk]
Agent with persistent memory. Tell it facts, quit, re-run, and ask again.

you > suggest a snack and some music

claude > Since you're allergic to peanuts, try hummus with carrot sticks or a
cheese-and-cracker plate (peanut-free). For music, a classic jazz pick: Miles
Davis's "Kind of Blue" or some Bill Evans to match your jazz taste.

you > quit
```

### What to notice
- In the first run the model called **`remember` twice**, splitting one sentence
  into two durable facts — then persisted them to disk.
- The second run opens with `[loaded 2 memories from disk]` — proof the state
  survived the restart.
- "suggest a snack and some music" contains neither "peanut" nor "jazz", yet
  `recall` surfaced both facts by **semantic** similarity and the answer used
  them. That's long-term memory doing its job.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Long first-run pause / download | embedding model being fetched | expected once; it's cached afterward |
| `ModuleNotFoundError: faiss` | `faiss-cpu` not installed | `pip install -r requirements.txt` |
| Nothing recalled after restart | `memory_store/` deleted, or nothing was ever remembered | tell it a durable fact first; don't delete the store |
| Recalls irrelevant facts | threshold too low for your data | raise `s > 0.25` in `recall` |
| Relevant fact missed | threshold too high, or `TOP_K` too small | lower the threshold / raise `TOP_K` |
| Dimension mismatch loading the index | `EMBED_MODEL` changed between runs | keep the model fixed, or delete `memory_store/` and rebuild |

---

## 6. Experiments (make it yours)

1. **Prove persistence (mastery check).** Session 1: "My daughter's name is Mia
   and she's turning 7." `quit`. Session 2: "What should I get for the birthday?"
   Confirm it recalls the name and age from disk.
2. **Tune the threshold.** Store a dozen varied facts, then try a borderline
   query. Sweep the `0.25` threshold up and down and watch which memories make it
   into the system prompt — you're tuning precision vs. recall.
3. **Inspect the sidecar.** Open `memory_store/memories.json` after a few turns
   and compare it to the terminal `[remembered]` lines — see exactly what the
   model chose to persist (and what it wisely skipped).

## 7. Mastered when…
The agent recalls a fact from a *previous run* and uses it correctly — write,
persist, reload, recall all working across a restart. Next: **Project 16** gives
the agent the ability to **write and run code** to answer data questions, using
Claude's server-side sandbox so model-written code never executes in your process.
