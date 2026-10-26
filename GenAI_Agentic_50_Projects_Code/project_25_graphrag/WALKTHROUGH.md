# Project 25 — Knowledge-graph / GraphRAG retrieval · Deep Walkthrough

> Vector search finds chunks that *look like* the query. It can't answer "how is
> Alice connected to the Falcon drone?" — a chain of relationships spread across
> several sentences. GraphRAG extracts **(entity, relation, entity) triples** into
> a directed graph and answers multi-hop questions by *traversing* it.

---

## 1. The mental model

Flat RAG embeds sentences independently, so a fact chain gets scattered and the
links between facts vanish. A knowledge graph keeps the links *explicit*:

```
  Text ──LLM──▶ triples ──▶ networkx DiGraph
                                  Alice ──founded──▶ Acme ──acquired──▶ Beta Corp
                                                                           │ built
                                                                           ▼
                                                      Falcon drone ◀─powers── Zephyr engine

  Question "How is Alice connected to the Falcon drone?"
     │
     ├─ find seed nodes in the question  → ['Alice', 'Falcon drone']
     ├─ collect edges within N hops of the seeds  (bounded traversal)
     └─ hand those edges to the LLM → it narrates the chain of hops
```

The multi-hop question is answerable *only* because the graph preserves
`Alice→Acme→Beta Corp→Zephyr→Falcon`. No single sentence states it; the **path**
does. Three sub-skills: structured **entity/relation extraction**, building a
**networkx `DiGraph`**, and **bounded graph traversal** to gather the relevant
subgraph. This project uses **networkx** for the in-memory graph — no vector
index, no FAISS here.

---

## 2. Code walkthrough (block by block)

### The source text and triple schemas
```python
import networkx as nx
...
TEXT = """
Alice founded Acme. Acme acquired Beta Corp. Beta Corp built the Zephyr engine.
Carol leads engineering at Acme. The Zephyr engine powers the Falcon drone.
Dave is a competitor; Dave's company Delta also builds drones.
"""

class Triple(BaseModel):
    source: str
    relation: str
    target: str

class Triples(BaseModel):
    triples: list[Triple]
```
- The text is a few sentences whose facts **interlock** — the connections span
  sentences, which is exactly what defeats flat RAG and motivates a graph.
- `Triple` is one directed edge (`source --relation--> target`); `Triples` wraps
  the list for structured output.

### Extraction: text → triples
```python
def extract_triples(client, text: str) -> list[Triple]:
    resp = client.messages.create(
        model=MODEL, max_tokens=800,
        system=("Extract (source, relation, target) triples from the text. "
                "Normalize entity names (consistent casing). JSON: triples[]."),
        messages=[{"role": "user", "content": text}],
        output_config={"format": {"type": "json_schema",
                                  "schema": Triples.model_json_schema()}},
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    return Triples.model_validate_json(raw).triples
```
- **"Normalize entity names (consistent casing)"** is load-bearing: if the model
  emits `Acme` in one triple and `acme` in another, the graph gets two *different*
  nodes and the path breaks. Normalisation is how a graph stays connected.

### Building the directed graph
```python
def build_graph(triples: list[Triple]) -> nx.DiGraph:
    g = nx.DiGraph()
    for t in triples:
        g.add_edge(t.source.strip(), t.target.strip(), relation=t.relation.strip())
    return g
```
- `nx.DiGraph` is a **directed** graph: `Alice --founded--> Acme` is not the same
  as the reverse. The relation rides on the edge as an attribute. `.strip()`
  trims stray whitespace — a second line of defence on name consistency.

### Seed finding: question → entry nodes
```python
def find_seeds(g: nx.Graph, question: str) -> list[str]:
    """Naive entity matching: any node name appearing in the question."""
    ql = question.lower()
    return [n for n in g.nodes if n.lower() in ql]
```
- The traversal has to start *somewhere*. Seeds are graph nodes whose name
  literally appears in the question. Deliberately **naive** (substring match) —
  the docstring flags it, and §6 invites you to improve it.

### Bounded traversal: gather the subgraph
```python
def subgraph_facts(g: nx.DiGraph, seeds: list[str], hops: int = 2) -> list[str]:
    """Collect edges within `hops` of any seed node (bounded traversal)."""
    nodes = set(seeds)
    frontier = set(seeds)
    for _ in range(hops):
        nxt = set()
        for n in frontier:
            nxt |= set(g.successors(n)) | set(g.predecessors(n))
        nodes |= nxt
        frontier = nxt
    facts = []
    for u, v, data in g.edges(data=True):
        if u in nodes and v in nodes:
            facts.append(f"{u} --{data['relation']}--> {v}")
    return facts
```
- A **breadth-first expansion**: start from the seeds, and each hop pulls in both
  `successors` *and* `predecessors` (traverse edges in either direction, even
  though the graph is directed — relationships connect both ways).
- `hops` **bounds** the expansion so a big graph doesn't dump everything into the
  prompt. After expanding the node set, it collects every edge **between included
  nodes** and formats each as a readable `A --rel--> B` string.
- This is the GraphRAG "retrieval" step: instead of top-k similar chunks, you
  return the *connected subgraph* around the question's entities.

### Answering from graph facts
```python
def answer(client, question: str, facts: list[str]) -> str:
    ctx = "\n".join(facts) or "(no connected facts found)"
    resp = client.messages.create(
        model=MODEL, max_tokens=400,
        system="Answer using ONLY these graph facts. Explain the chain of hops.",
        messages=[{"role": "user", "content": f"GRAPH FACTS:\n{ctx}\n\nQ: {question}"}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")
```
- The context is the subgraph's edges, not raw text. "**Explain the chain of
  hops**" asks the model to *show its reasoning path* — the point of GraphRAG is
  the traceable chain, not just the answer.
- `or "(no connected facts found)"` handles the empty-subgraph case gracefully.

### main: extract once, then query
```python
print("Extracting knowledge graph from the text...")
triples = extract_triples(client, TEXT)
g = build_graph(triples)
print(f"   graph: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges")
for u, v, d in g.edges(data=True):
    print(f"     {u} --{d['relation']}--> {v}")
...
seeds = find_seeds(g, q)
print(f"   [seeds] {seeds}")
facts = subgraph_facts(g, seeds, hops=3)
print(f"\nclaude > {answer(client, q, facts)}\n")
```
- The graph is built **once** at startup (one extraction call), then every
  question is answered by cheap local traversal + one answer call. Note the loop
  uses **`hops=3`**, wider than the function's default of 2 — enough to span the
  five-node Alice→Falcon chain.

---

## 3. Running it

```bash
cd project_25_graphrag
pip install -r requirements.txt       # anthropic, python-dotenv, pydantic, networkx
# NOTE: no faiss / sentence-transformers here — this project has no vector index

export ANTHROPIC_API_KEY=sk-ant-...   # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-... # Windows (new terminal after)

python main.py
```
A key is required — extraction and answering are API calls. No model downloads
(no embedder), so startup is quick.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. Extracted triples and phrasing vary by
> run; the traversal behaviour is the point.

```
Extracting knowledge graph from the text...
   graph: 8 nodes, 7 edges
     Alice --founded--> Acme
     Acme --acquired--> Beta Corp
     Beta Corp --built--> Zephyr engine
     Carol --leads engineering at--> Acme
     Zephyr engine --powers--> Falcon drone
     Dave --competitor of--> Acme
     Delta --builds--> drones

Ask a multi-hop question, or 'quit'.
Try: 'How is Alice connected to the Falcon drone?'

you > How is Alice connected to the Falcon drone?
   [seeds] ['Alice', 'Falcon drone']

claude > Alice is connected to the Falcon drone through a chain of hops:
Alice founded Acme, which acquired Beta Corp, which built the Zephyr engine,
and the Zephyr engine powers the Falcon drone.

you > quit
```

### What to notice
- The startup dump shows the **whole extracted graph** — your first check that
  extraction + name normalisation worked (one `Acme`, not two).
- `[seeds] ['Alice', 'Falcon drone']` — both endpoints of the question matched
  nodes, so the traversal had two anchors to bridge.
- The answer **narrates the exact path** Alice→Acme→Beta Corp→Zephyr→Falcon. No
  single input sentence contains that chain — flat RAG would retrieve one hop and
  stop. That contrast *is* the lesson.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | no key | export it or use a `.env` |
| Path breaks mid-chain | entity names extracted inconsistently (`Acme`/`acme`) | reinforce "normalize entity names"; `.strip()` already helps |
| `[seeds] []` → "(no connected facts found)" | question wording doesn't match any node name | loosen seed matching (alias/fuzzy) or phrase the question with exact entity names |
| Answer invents facts not in the graph | model ignored "ONLY these graph facts" | keep that constraint; check the facts list actually contains the chain |
| Chain too long, no answer | `hops` too small to span it | raise `hops` (main uses 3); confirm with `number_of_edges` |
| `KeyError: 'relation'` | an edge added without the attribute | always set `relation=...` in `add_edge` (the code does) |

---

## 6. Experiments (make it yours)

1. **Compare to flat RAG.** Embed the six sentences and vector-retrieve for the
   Alice→Falcon question. Watch it surface one hop and miss the chain — then run
   GraphRAG on the same question and contrast.
2. **Sweep the hop bound.** Set `hops=1`, `2`, `3`. At which hop does the
   Alice→Falcon path become answerable? Print the facts list each time to see the
   subgraph grow.
3. **Fix the naive seeding.** Replace substring matching with embedding-based
   entity linking (embed node names, match the question's nouns by similarity) so
   "the drone made by Acme's subsidiary" still finds the right seeds.

## 7. Mastered when…
A multi-hop (A→B→C) question is answered by **traversal** where flat RAG fails,
and you can point to the extracted graph and the hop path that produced the
answer — while watching for noisy extraction (normalise names, bound the hops).
Next: **Project 26 (RAG evaluation)** stops the guesswork — it *measures* RAG
pipelines on faithfulness, relevance, and context precision with an
LLM-as-judge, so you choose variants by data, not vibes.
