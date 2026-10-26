# Project 18 — Capstone: Personal Research Assistant · Deep Walkthrough

> The Tier 2 capstone. **One** agent that turns a topic into a cited, self-revised
> research brief and remembers it — composing plan (P14) + web gather (P11) +
> draft & reflect (P13) + persistent memory (P15) into a single pipeline.

---

## 1. The mental model

Each Tier 2 project taught one capability. Real agents combine them. This one runs
a fixed **pipeline** where the plan is the *spine* — it keeps the agent from
wandering, and each later stage operates on the stage before it.

```
   topic
     │
   1. PLAN       ─ structured output ─▶ [subtopic, subtopic, …]   (Project 14)
     │
   2. GATHER     ─ web_search / web_fetch per subtopic ─▶ findings (Project 11)
     │
   3. DRAFT      ─ write a cited brief from findings              (Project 13)
     │
   4. REFLECT    ─ critique (structured) → revise if it fails     (Project 13)
     │
   5. REMEMBER   ─ embed the brief into FAISS + JSON sidecar      (Project 15)
     │
   cited, self-revised research brief
```

The design point: the plan's subtopics drive the gather loop, the findings drive
the draft, the critique drives the revision. One class, `ResearchAssistant`,
holds the model client, the embedder, and the index — the whole pipeline as
methods.

---

## 2. Code walkthrough (block by block)

### Setup — the agent owns a client, an embedder, and an index
```python
MODEL = "claude-opus-5-5"
EMBED_MODEL = "all-MiniLM-L6-v2"
STORE_DIR = Path(__file__).parent / "brief_memory"
STORE_DIR.mkdir(exist_ok=True)

WEB_TOOLS = [
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 5},
    {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3},
]

class Plan(BaseModel):
    subtopics: list[str]

class Critique(BaseModel):
    passed: bool
    issues: list[str]
```
- The two schemas are lifted straight from Projects 14 (`Plan`) and 13
  (`Critique`) — structured output is the glue that lets each stage hand clean
  data to the next.
- `WEB_TOOLS` reuses Project 11's server-side tools, capped at 5 searches / 3
  fetches.

```python
class ResearchAssistant:
    def __init__(self):
        self.client = anthropic.Anthropic()
        self.embedder = SentenceTransformer(EMBED_MODEL)
        self.dim = self.embedder.get_sentence_embedding_dimension()
        self.index = faiss.IndexFlatIP(self.dim)
        self.facts: list[str] = []
```
- One object carries all the machinery — the composition is literally "the methods
  of this class, called in order".

### Stage 1 — Plan (structured decomposition)
```python
    def plan(self, topic: str) -> list[str]:
        resp = self.client.messages.create(
            model=MODEL, max_tokens=400,
            system="Break the research topic into 3-4 focused subtopics.",
            messages=[{"role": "user", "content": f"TOPIC: {topic}\nReturn JSON subtopics[]."}],
            output_config={"format": {"type": "json_schema",
                                      "schema": Plan.model_json_schema()}},
        )
        raw = "".join(b.text for b in resp.content if b.type == "text")
        return Plan.model_validate_json(raw).subtopics
```
- Same technique as Project 14's planner: a clean `list[str]` of subtopics that
  becomes the spine of the whole run.

### Stage 2 — Gather (web tools, per subtopic)
```python
    def gather(self, subtopic: str) -> str:
        messages = [{"role": "user",
                     "content": f"Research this and summarize key facts with sources: {subtopic}"}]
        while True:
            resp = self.client.messages.create(
                model=MODEL, max_tokens=1500,
                system="Use web tools, then give a factual summary with a Sources: list.",
                tools=WEB_TOOLS, messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason == "pause_turn":
                continue
            return "".join(b.text for b in resp.content if b.type == "text")
```
- Project 11 in a method: the `pause_turn` resume loop and the `Sources:`
  grounding requirement, run **once per subtopic**. The caller concatenates the
  summaries into one `findings` blob.

### Stages 3 & 4 — Draft, then reflect + revise
```python
    def draft(self, topic: str, findings: str) -> str:
        resp = self.client.messages.create(
            model=MODEL, max_tokens=1500,
            system="Write a concise, well-structured research brief with citations.",
            messages=[{"role": "user", "content": f"TOPIC: {topic}\n\nFINDINGS:\n{findings}"}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")

    def refine(self, topic: str, brief: str) -> str:
        resp = self.client.messages.create(
            model=MODEL, max_tokens=400,
            system="Critique the brief for accuracy, completeness, clarity. JSON: passed+issues.",
            messages=[{"role": "user", "content": f"TOPIC: {topic}\n\nBRIEF:\n{brief}"}],
            output_config={"format": {"type": "json_schema",
                                      "schema": Critique.model_json_schema()}},
        )
        crit = Critique.model_validate_json(
            "".join(b.text for b in resp.content if b.type == "text"))
        if crit.passed:
            return brief
        print(f"   [refining — issues: {crit.issues}]")
        resp = self.client.messages.create(
            model=MODEL, max_tokens=1500,
            system="Revise the brief to fix every listed issue.",
            messages=[{"role": "user",
                       "content": f"BRIEF:\n{brief}\n\nFIX:\n{chr(10).join(crit.issues)}"}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")
```
- `draft` turns the gathered findings into a brief; `refine` is Project 13's
  reflection pattern, but **single-pass** — one critique, and a revision only if
  it didn't pass. (Compare to P13's multi-round loop; the capstone keeps it to one
  pass to bound cost.)

### Stage 5 — Remember
```python
    def remember(self, topic: str, brief: str):
        fact = f"Researched '{topic}'. Summary: {brief[:300]}"
        vec = self.embedder.encode([fact], normalize_embeddings=True)
        self.index.add(np.asarray(vec, dtype="float32"))
        self.facts.append(fact)
        (STORE_DIR / "facts.json").write_text(json.dumps(self.facts), encoding="utf-8")
```
- Project 15's write path: embed a short summary of the brief, add it to the FAISS
  index, and persist the facts list to disk. (This capstone writes the JSON
  sidecar; it doesn't reload on startup, so it records runs rather than recalling
  them mid-session.)

### The pipeline, assembled
```python
    def run(self, topic: str) -> str:
        subs = self.plan(topic)
        print(f"   plan: {subs}")
        findings = ""
        for s in subs:
            print(f"   gathering: {s}")
            findings += f"\n## {s}\n{self.gather(s)}\n"
        brief = self.draft(topic, findings)
        brief = self.refine(topic, brief)
        self.remember(topic, brief)
        return brief
```

| Line | Stage | Reused from |
|------|-------|-------------|
| `self.plan(topic)` | decompose into subtopics | Project 14 |
| `self.gather(s)` per subtopic | web research + sources | Project 11 |
| `self.draft(...)` | write the brief | Project 13 |
| `self.refine(...)` | critique + revise | Project 13 |
| `self.remember(...)` | persist to vector store | Project 15 |

- The whole agent is **five method calls in order**. That readability is the
  reward for building each piece on its own first.

---

## 3. Running it

```bash
cd project_18_research_assistant
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
`requirements.txt` is the union of this tier's deps: `pydantic`,
`sentence-transformers`, `faiss-cpu`, `numpy`. The **first run downloads the
embedding model** (cached afterward), and web search must be available to your
key. Enter a topic at `topic >`.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. This is a long, multi-stage pipeline;
> real subtopics, sources, and whether a refine pass fires will vary. Shown
> abridged.

```
Personal research assistant (plan + gather + draft + reflect + remember).
Give it a topic. Try: 'The current state of solid-state batteries.'

topic > The current state of solid-state batteries.

   plan: ['Core technology and how solid-state differs from Li-ion',
          'Leading companies and recent milestones',
          'Remaining technical challenges', 'Timeline to mass production']
   gathering: Core technology and how solid-state differs from Li-ion
   gathering: Leading companies and recent milestones
   gathering: Remaining technical challenges
   gathering: Timeline to mass production
   [refining — issues: ['Timeline section lacks a concrete date range', 'Add a source for the energy-density claim']]

============================================================
# The Current State of Solid-State Batteries

## Overview
Solid-state batteries replace the liquid electrolyte of lithium-ion cells with a
solid electrolyte, promising higher energy density and improved safety...

## Leading Players & Milestones
Several automakers and specialist firms have reported pilot-line cells...

## Remaining Challenges
Dendrite formation, interface resistance, and manufacturing scale remain the key
hurdles...

## Outlook
Limited commercial deployment is expected first in premium/niche segments before
broader adoption later this decade.

Sources:
- https://...
- https://...
============================================================

topic > quit
```

### What to notice
- The **plan prints first** — four subtopics that become the brief's sections. The
  plan is the spine; the agent doesn't wander off-topic.
- One `gathering:` line per subtopic, each a Project 11 web-research call with its
  own `Sources:`.
- The `[refining — issues: …]` line means the critique **failed once** and a
  revision ran. On a clean draft that line wouldn't appear — the brief would pass
  reflection on the first look.
- The final brief is **cited and structured**, and a summary was quietly written
  to `brief_memory/facts.json`.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Long first-run pause | embedding model downloading | expected once; cached afterward |
| `ValidationError` on plan/critique | model returned non-schema text | keep `output_config`; ensure SDK supports `json_schema` output |
| 400 on `web_search_20260209` | web tools unavailable / SDK too old | upgrade `anthropic`; confirm web tools enabled for your key |
| Gather loops on `pause_turn` | partial content not appended before retry | append `resp.content` each iteration, then `continue` (as written) |
| Brief lacks citations | findings had no sources to cite | the gather prompt requires `Sources:` — re-run; flag weak subtopics |
| Slow / costly runs | 3–4 subtopics × web tools × draft+refine | reduce subtopics in the plan prompt, or lower `max_uses` |

---

## 6. Experiments (make it yours)

1. **Make reflection multi-round.** `refine` critiques once. Turn it into Project
   13's bounded loop (critique → revise → re-critique up to N rounds) and compare
   brief quality against the single-pass version.
2. **Close the memory loop.** This capstone writes to `brief_memory/` but doesn't
   reload or recall. Add Project 15's load-on-startup + `recall`, inject prior
   briefs into the plan stage, and research two related topics in a row to see it
   build on the first.
3. **Tune the spine.** Change the plan prompt to "5-6 subtopics" and watch the
   brief get broader but slower/costlier — feel how the plan governs the entire
   run's scope and budget.

## 7. Mastered when…
One agent turns a topic into a well-cited, self-revised brief and remembers it —
you can trace plan → gather → draft → reflect → remember and name which earlier
project each stage came from. **You now own the single-agent layer.** Next: Tier 4
goes *multi-agent* — multiple specialized agents coordinating via LangGraph,
starting with **Project 19** onward in the retrieval track and graph orchestration
beyond.
