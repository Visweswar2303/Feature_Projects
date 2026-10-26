# Project 7 — Minimal RAG with Citations · Deep Walkthrough

> Join Project 6's retrieval to a Claude call: retrieve the relevant chunks,
> stuff them into the prompt, answer **only** from them (refusing otherwise), and
> cite the sources. This is the canonical GenAI app.

---

## 1. The mental model

**RAG = Retrieval-Augmented Generation.** Project 6 gave you retrieval; Project 4
gave you a controlled model call. RAG bolts them together: find the right context
by meaning, then let the model phrase an answer *grounded in that context* — not
in its training-data memory.

```
   question ──▶ retrieve (embed + FAISS top-k) ──▶ best chunks
                                                       │ format with [Source n] tags
                                                       ▼
        system: "answer ONLY from context; else refuse; cite sources"
                                                       │
                              create(system, user=CONTEXT+QUESTION)
                                                       ▼
                       grounded, cited answer  —or—  "That's not covered
                                                      in the documents."
```

Two guardrails make it trustworthy:
1. **Grounding**: the system prompt forbids answering from outside the context.
2. **An escape hatch**: an exact refusal string when the answer isn't there —
   this is what stops confident hallucination.

---

## 2. Code walkthrough (block by block)

### Config
```python
MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
TOP_K = 3
```
- Both worlds in one file: a Claude model for generation **and** the local
  embedder from Project 6 for retrieval. `TOP_K = 3` — how many chunks to inject
  as context.

### Chunking (same idea as Project 6, compact form)
```python
def chunk(text, size=200, overlap=40) -> list[str]:
    text = " ".join(text.split())
    out, start, step = [], 0, size - overlap
    while start < len(text):
        end = min(start + size, len(text))
        b = max(text.rfind(". ", start, end), text.rfind(" ", start, end))
        if b > start and end < len(text):
            end = b + 1
        out.append(text[start:end].strip())
        start += step
    return [c for c in out if c]
```
- Identical overlap-and-boundary strategy to Project 6 (here `size=200`). Same
  reasoning: overlap keeps straddling sentences retrievable; the boundary search
  avoids mid-word cuts.

### The `MiniRAG` class — build the index once
```python
class MiniRAG:
    def __init__(self):
        self.embedder = SentenceTransformer(EMBED_MODEL)
        self.chunks = chunk(NOTES)
        vecs = self.embedder.encode(self.chunks, normalize_embeddings=True)
        self.index = faiss.IndexFlatIP(vecs.shape[1])
        self.index.add(np.asarray(vecs, dtype="float32"))
        self.client = anthropic.Anthropic()
```
- Everything expensive happens **once** at construction: load the embedder, chunk
  the notes, embed to **unit vectors** (`normalize=True`), build the
  inner-product index (= cosine on unit vectors), and create the Anthropic
  client. The REPL then reuses this prebuilt state for every question.

### Retrieve — meaning search
```python
    def retrieve(self, query, k=TOP_K) -> list[tuple[int, float]]:
        q = self.embedder.encode([query], normalize_embeddings=True)
        scores, ids = self.index.search(np.asarray(q, dtype="float32"), k)
        return list(zip(ids[0].tolist(), scores[0].tolist()))
```
- Embeds the query the same way, searches the index, and returns `(chunk_index,
  score)` pairs — this is Project 6's search, now a reusable method.

### Augment — format context with source tags
```python
    def answer(self, query) -> str:
        hits = self.retrieve(query)

        context = "\n\n".join(
            f"[Source {i+1} | chunk #{idx} | relevance {score:.2f}]\n{self.chunks[idx]}"
            for i, (idx, score) in enumerate(hits)
        )
```
- Each retrieved chunk is wrapped in an explicit, numbered **`[Source n | chunk #
  | relevance]`** header. These tags give the model stable labels to cite and let
  *you* trace any claim back to a specific chunk and its relevance score.

### Generate — grounding + refusal + citation
```python
        system = (
            "You answer using ONLY the provided context. If the answer is not in "
            "the context, reply exactly: 'That's not covered in the documents.' "
            "Cite the Source numbers you used in brackets, e.g. [Source 1]."
        )
        user = f"CONTEXT:\n{context}\n\nQUESTION: {query}\n\nANSWER (cite sources):"

        resp = self.client.messages.create(
            model=MODEL, max_tokens=512,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")
```

| Prompt piece | Role |
|--------------|------|
| "answer using ONLY the provided context" | **grounding** — no outside knowledge |
| "reply exactly: 'That's not covered in the documents.'" | **refusal hatch** — a fixed, detectable string when context is insufficient |
| "Cite the Source numbers ... [Source 1]" | **attribution** — every claim traces to a chunk |
| `user` = CONTEXT + QUESTION | the retrieved chunks are injected *as the prompt*, not learned |

- The retrieved chunks live in the **user** message; the rules live in **system**
  — same separation Project 1 taught. The answer is assembled from `text` blocks
  as always.

### The REPL
```python
    rag = MiniRAG()           # build once (downloads embedder on first run)
    while True:
        q = input("you > ").strip()
        ...
        print(f"\nclaude > {rag.answer(q)}\n")
```
- Build the RAG once, then answer questions interactively. `quit`/`exit`/`q` and
  Ctrl-C/Ctrl-D exit cleanly.

---

## 3. Running it

```bash
cd project_07_minimal_rag
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

This project **needs an API key** (it calls Claude for generation) **and**
downloads the local embedder on the **first run** (~80MB, cached after). Ask
about the company-policy notes at the `you >` prompt.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Wording varies; the grounded-answer and
> refusal behaviour is the point.

```
Building the mini-RAG (first run downloads the embedder)...
Ask about the company policy notes (or 'quit').

you > how many sick days do I get?

claude > You get 10 paid sick days per year, and a doctor's note is required
after three consecutive sick days. [Source 1]

you > what's the parking policy?

claude > That's not covered in the documents.

you > can I work from home and how much are meals reimbursed?

claude > You can work from home up to 3 days per week with manager approval
[Source 1], and meals are reimbursed up to $40/day while travelling [Source 2].

you > quit
bye
```

### What to notice
- The first answer is **grounded and cited** — it states only what the sick-leave
  chunk says and tags `[Source 1]`.
- "parking policy?" returns the **exact refusal string** — the notes contain no
  parking info, so the escape hatch fires instead of a made-up answer.
- The third question pulls from two different chunks and cites **both** sources —
  retrieval found multiple relevant pieces and the model attributed each claim.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| First run slow / download error | embedder model downloading on first use | run once online to cache it; later runs are offline-fast |
| Model answers things **not** in the notes | refusal/grounding instruction weakened or removed | keep the "answer using ONLY the provided context ... reply exactly" lines in `system` |
| Refuses even when the answer is present | relevant chunk didn't make the top-`TOP_K` | raise `TOP_K`, or tune `chunk` size so the fact lands in a retrievable chunk |
| No `[Source n]` citations appear | model ignored the citation rule | reinforce the "Cite the Source numbers" instruction; keep the source tags in `context` |
| `ModuleNotFoundError: faiss` | wrong FAISS package | install `faiss-cpu` (per `requirements.txt`) |

---

## 6. Experiments (make it yours)

1. Ask "how many sick days?" (cited answer) then "what's the parking policy?"
   (refusal) back to back — confirm the system reliably distinguishes covered
   from uncovered questions.
2. **Remove the refusal sentence** from `system` and re-ask "what's the parking
   policy?" — watch it start hallucinating a confident but ungrounded answer.
   Restore it. That one instruction is the guardrail.
3. Lower `TOP_K` to `1` and ask a question whose answer spans two chunks (like the
   work-from-home + meals one) — see how too little retrieved context forces an
   incomplete or refused answer.

## 7. Mastered when…
The bot **refuses when the docs don't cover a question**, and every claim traces
to a chunk via its `[Source n]` citation. This is *plain* RAG. Next: **Project 8**
builds the atom of agents — a single tool call handled by a manual loop — and
Tier 3 later makes retrieval itself **agentic** (the model decides how to
retrieve, grades relevance, and self-corrects).
