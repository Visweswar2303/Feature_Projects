# 02 — RAG Pipeline

How retrieval-augmented generation works in this platform, from basics to tuning.

---

### Q1. What is RAG, in one sentence?

Retrieve the most relevant document chunks for a question, paste them into the prompt as
context, and let the LLM answer **using that context** — so the answer is grounded in your
data instead of the model's memory.

---

### Q2. What are the stages of the RAG pipeline here?

```
ingest → chunk → embed → store (ChromaDB)        [offline, done once per document]
question → embed → retrieve → re-rank → build prompt → LLM answer   [per query]
```

> **Implemented in this project:** ingestion is `POST /ingest`; the per-query path is
> `POST /search` (retrieve only) and `POST /ask` (retrieve + answer). Retrieval logic
> lives in the vector-store service; `services/rag/` holds the chain glue.

---

### Q3. What is chunking and how do I choose chunk size?

A document is split into smaller passages ("chunks") because (a) embeddings capture meaning
better over a focused passage than a whole 50-page SOP, and (b) you must fit retrieved text
inside the LLM's context window.

Rules of thumb used here:
- **SOPs / regulatory text** → smaller chunks (300–500 tokens) with overlap, because a
  single clause carries the answer and you want precision.
- **Scientific literature / dossiers** → larger chunks (800–1000 tokens), because meaning
  spans paragraphs.
- Always keep **overlap** (~10–15%) so a sentence split across a boundary isn't lost.

---

### Q4. How does ChromaDB store and search vectors?

Each chunk becomes a fixed-length vector (embedding). ChromaDB stores the vector + the
original text + metadata (product, jurisdiction, department). At query time it embeds the
question and finds the nearest vectors by cosine similarity, using an **HNSW** index
(a navigable graph — approximate but very fast) rather than scanning every vector.

> **Implemented in this project:** `CHROMA_PERSIST_DIR=./vector-store/chromadb` makes the
> store **persistent on disk**, so vectors survive restarts (see Docker volume note in
> `11_DevOps_MCP_PowerBI.md`). Collections are organized by domain: `drug_formulations`,
> `regulatory_docs`, `sops`, `scientific_literature`, `enterprise_knowledge`.

---

### Q5. What is `top_k` vs `fetch_k`?

- `fetch_k` — how many candidate chunks the vector search pulls first (a wide net).
- `top_k` — how many actually go into the prompt after re-ranking/MMR trims the net.

> **Implemented in this project:** `RAG_FETCH_K=20` fetches 20 candidates, then
> `RAG_TOP_K=5` keeps the best 5 for the prompt.

---

### Q6. What is MMR (Maximal Marginal Relevance) and when do I use it?

Plain top-k can return 5 chunks that all say the *same* thing. MMR balances **relevance to
the query** against **diversity among the chosen chunks**, so you get coverage instead of
five paraphrases of one sentence. Use it when documents are repetitive (SOPs often are).

> **Implemented in this project:** toggled by `RAG_USE_MMR=true`; the relevance/diversity
> trade-off is `RAG_MMR_LAMBDA=0.5` (1.0 = pure relevance, 0.0 = pure diversity).

---

### Q7. What is Cross-Encoder re-ranking and why is it better than vector search alone?

Vector search is a **bi-encoder**: question and chunk are embedded *separately*, so it's
fast but approximate. A **cross-encoder** feeds the question and a candidate chunk *together*
into a model that scores their true relevance — much more accurate, but too slow to run over
the whole database. So the pattern is: vector search to get `fetch_k` candidates cheaply →
cross-encoder re-ranks them → keep `top_k`. Best of both.

---

### Q8. What is semantic caching?

If a clinician asks a question that is *semantically* the same as one answered minutes ago
("safety profile of Drug A in liver impairment" vs "Drug A safety for hepatic patients"),
semantic caching recognizes the match by embedding similarity and returns the cached answer
— cutting both latency and OpenAI cost. (Distinct from exact-string caching, which would
miss the reworded question.)

---

### Q9. How do you evaluate the RAG pipeline? What metrics?

Using **RAGAS**, four metrics matter:
- **Faithfulness** — is the answer supported by the retrieved context? (hallucination check)
- **Answer relevance** — does it actually address the question?
- **Context precision** — are the retrieved chunks on-topic?
- **Context recall** — did retrieval find *all* the chunks needed to answer?

A low faithfulness score with high relevance is the classic hallucination signature — see
`06_LLM_Wrong_Answers_and_Fixes.md`.

---

### Q10. What happens if retrieved context is longer than the model's context window?

You must trim. Strategies: lower `top_k`, use smaller chunks, summarize/compress the
retrieved context before the final prompt ("map-reduce" or "contextual compression"), or
pick a model with a larger window. The platform's first lever is `RAG_TOP_K`.

---

### Q11. How do you handle a question that needs multiple documents (multi-hop)?

Single-shot RAG retrieves once. Multi-hop questions ("compare the deviation handling in
SOP-114 against the FDA guidance") need either (a) retrieval over multiple collections, or
(b) an **agent** that retrieves, reasons, then retrieves again. That is exactly when the
LangGraph agent earns its place — see `04_Agents_and_MultiAgent.md`.

---

### Q12. Why embed the question with the *same* model used for the documents?

A vector from one embedding model is not comparable to a vector from another — they map
meaning into different coordinate systems, so cosine similarity between them is noise. The
question and the chunks must live in the **same vector space**, which means the **same
embedding model** must be used for both ingestion and query time.

> **Implemented in this project:** the embedding model is set once (`EMBEDDING_MODEL`) and
> used by both the `POST /ingest` path and the `POST /search` / `POST /ask` paths. If you
> ever change the model, you must **re-embed the entire corpus** — old vectors become
> meaningless against new query vectors.

---

### Q13. What happens when the user's question has no good answer in the corpus?

Vector search *always* returns the `top_k` nearest chunks — even if the nearest ones are
still far away. So "nothing relevant" looks identical to "relevant" unless you check the
**similarity score**. Without a floor, the model is handed weak context and will often
answer anyway — a hallucination waiting to happen.

The fix is a **relevance threshold**: if the best chunk's score is below a cutoff, treat it
as "no answer found" and have the model abstain ("I don't have information on that in the
available documents") instead of guessing.

> **Implemented in this project:** a minimum similarity threshold gates retrieval; below it,
> the system returns an explicit "not found" rather than forwarding weak context to the LLM.
> This is the first line of defence against hallucination — see
> `06_LLM_Wrong_Answers_and_Fixes.md`.

---

### Q14. Does chunk order in the prompt matter? ("Lost in the middle")

Yes. LLMs attend most strongly to the **beginning and end** of their context and can
*overlook information buried in the middle* — the well-documented "lost in the middle"
effect. If your single most relevant chunk is placed 3rd of 5, the model may underweight it.

Mitigation: after re-ranking, **reorder** so the highest-scored chunks sit at the start and
end of the context block, not the middle. It costs nothing and measurably improves answers
on long contexts.

---

### Q15. How do you keep the LLM citing its sources?

Because each chunk carries metadata (document name, section, jurisdiction), you can instruct
the model to **quote the source** for every claim and attach the chunk's identifier. Two
things make this reliable: (a) a prompt that *demands* a citation per statement, and (b)
small chunks, so a citation points to a precise clause rather than a whole document.

> **Implemented in this project:** retrieved chunks keep their source metadata through to the
> prompt, so answers can name the originating SOP / regulatory document — essential for the
> audit reproducibility requirement in `10_Compliance_and_Regulatory.md`.

---

### Q16. What is the difference between `POST /search` and `POST /ask`?

- **`/search`** runs retrieval *only* — it returns the ranked chunks. Use it to inspect what
  the system *would* feed the model, to debug retrieval, or to build your own answer layer.
- **`/ask`** runs the full chain — retrieve **and** generate — and returns a written answer
  grounded in those chunks.

> **Implemented in this project:** separating the two lets you evaluate retrieval quality
> (did we fetch the right chunks?) independently from generation quality (did the model use
> them well?). That separation is exactly what the RAGAS context-vs-answer metrics measure.

---

### Q17. Why not just use a bigger context window and skip retrieval entirely?

"Stuff the whole corpus into a huge context window" fails on four counts:

1. **Cost** — you pay per token on every query; sending an entire SOP library each time is
   enormous and recurring, versus embedding it *once*.
2. **Latency** — larger inputs are slower to process.
3. **Lost in the middle** (Q14) — the model's attention degrades over very long inputs, so
   more context can mean *worse* answers, not better.
4. **No provenance** — a dumped corpus gives you no clean way to say *which* document the
   answer came from.

Retrieval is not a workaround for small windows; it is a **precision and accountability
mechanism** that remains valuable no matter how large windows get.

---

### Q18. How often should the vector store be re-indexed or updated?

Documents change — SOPs get revised, new regulatory guidance is issued. Three strategies:

- **Incremental upsert** — when one document changes, re-chunk and re-embed *only that
  document*, replacing its vectors. Cheapest; the default for routine updates.
- **Full re-index** — required when you change the embedding model, chunking strategy, or
  chunk size (all existing vectors become inconsistent with new ones).
- **Soft-delete + version** — keep superseded versions flagged rather than deleted, so an
  audit can reproduce what the system *would have answered* at an earlier date.

> **Implemented in this project:** routine changes go through incremental `POST /ingest`
> upserts; the versioning concern ties into the audit-reproducibility design in
> `10_Compliance_and_Regulatory.md`.

---

### Q19. What exactly is the "context" string that gets sent to the LLM?

It is the `top_k` surviving chunks, concatenated with separators, usually each prefixed by
its source label, then wrapped in an instruction like *"Answer the question using only the
context below. If the answer is not in the context, say you don't know."* The quality of
that wrapper prompt is as important as retrieval itself — it is what keeps the model
*grounded* rather than falling back on parametric memory.

---

### Q20. If two chunks contradict each other, what should happen?

This is common with regulatory text (an old guidance vs. a new one) or SOP versions. Options,
in order of sophistication:

1. **Surface both** — let the model present the conflict rather than silently pick one.
2. **Prefer by metadata** — use recency / jurisdiction / version metadata to rank the
   authoritative chunk higher.
3. **Escalate** — flag the contradiction for human review rather than answering.

The dangerous failure is silent resolution — the model confidently picking one side with no
signal that a conflict existed. Metadata-aware ranking plus a prompt that is told to flag
disagreement is the safe pattern.

---

### Q21. What is the difference between cosine similarity and dot product, and why does it matter?

**Cosine** measures the *angle* between two vectors, ignoring their length; **dot product**
multiplies magnitude *and* direction, so longer vectors score higher. If embeddings aren't
normalized, dot product lets a "larger" vector dominate regardless of true relevance. The safe
default for text retrieval is cosine (or dot product over *normalized* vectors, which is
mathematically the same thing). Mismatching the metric your embeddings were trained for quietly
degrades retrieval — it's a subtle, easy-to-miss bug.

---

### Q22. What are `efSearch` and `M` in HNSW, and when would you tune them?

They control the recall/speed trade-off of the HNSW graph index:

- **`M`** — how many neighbors each node links to (graph connectivity). Higher `M` = better
  recall, more memory, slower build.
- **`efSearch`** — how many candidates the search explores at query time. Higher = better
  recall, slower queries.

You tune them when approximate search is **missing chunks it should find** (raise `efSearch`
first — it's a query-time knob needing no re-index) or when memory/latency is tight (lower `M`).
Most teams never touch these and silently accept default recall — worth checking if retrieval
quietly misses known-present documents (`12` Q4).

---

### Q23. What is query expansion / rewriting and when does it help RAG?

The raw user question is sometimes a poor retrieval query — too terse, full of pronouns, or
phrased unlike the documents. **Query rewriting** uses an LLM to reformulate it (expand
acronyms, add synonyms, split a compound question) *before* retrieval. It helps most on
conversational follow-ups ("what about in liver patients?" → "safety profile of Drug A in
hepatic impairment") and vocabulary mismatches. The cost is an extra LLM call and the risk of
rewriting the intent away — so validate it against context recall rather than assuming it helps.

---

### Q24. What is HyDE (Hypothetical Document Embeddings)?

HyDE flips retrieval around: instead of embedding the *question*, you have the LLM draft a
*hypothetical answer* to it, then embed **that** and retrieve documents similar to it. The
intuition is that an answer looks more like the target document than a question does, improving
semantic match. It can boost recall on hard queries, but it adds a generation step and can
mislead if the hypothetical answer hallucinates in a direction away from the real documents —
useful to know as a technique, used cautiously in a grounding-critical setting.

---

### Q25. How do you evaluate retrieval *independently* of the LLM?

Use retrieval-only metrics on a labeled set where you know which chunk(s) *should* be retrieved
for each question:

- **Recall@k** — did the correct chunk appear in the top-k?
- **MRR (Mean Reciprocal Rank)** — how high did the correct chunk rank?
- **Context precision/recall** (RAGAS) — on-topic and complete?

Because these never invoke generation, they isolate "did we *find* the right evidence" from
"did the model *use* it well" — the exact split that drives the retrieval-vs-generation triage
in `06`. Fix retrieval here before touching prompts.

---

### Q26. Does RAG remove the need to ever fine-tune? 

No — they solve different problems and compose. RAG governs *what knowledge* is available at
answer time (facts, freshness, citations); fine-tuning governs *behavior* (format, tone,
domain terminology, reliable abstention). You might RAG for the pharma facts *and* lightly
fine-tune so the model reliably produces the cited, conservative output style you want (`09`
Q10). The mistake is using fine-tuning to inject *facts* — that's RAG's job, and fine-tuned
facts are stale and un-citable.

---

### Q27. What is "contextual retrieval" / adding context to chunks before embedding?

A refinement where, before embedding, each chunk is prepended with a short LLM-generated
description of its place in the document ("This chunk is from SOP-114 §3.2, on deviation
handling thresholds"). This gives an otherwise-ambiguous chunk enough context to embed and
match correctly — solving the problem where a chunk like "the limit is 2.0%" is meaningless in
isolation. It costs extra processing at ingestion but can meaningfully improve retrieval on
documents full of back-references, which regulatory text often is.

---

### Q28. How should conversational memory interact with retrieval in a multi-turn chat?

Each new turn may depend on prior ones ("what about *its* contraindications?"). Two patterns:
(a) **rewrite** the follow-up into a standalone query using the conversation history before
retrieving (Q23), or (b) retrieve on the raw turn and let the LLM resolve references from the
history in context. Rewriting is more reliable for retrieval accuracy. Crucially, chat history
is *untrusted input* too — it can carry injected instructions across turns, so the same
data/instruction separation applies (`05` Q6).

---

### Q29. What is parent-document / small-to-big retrieval?

A technique that separates the unit you *search* from the unit you *read*. You embed and
retrieve on **small, precise chunks** (good for matching), but then feed the LLM the **larger
parent passage** that chunk came from (good for context). This resolves the chunking tension
(`02` Q3) — you get small-chunk retrieval precision *and* large-chunk answer context, instead of
compromising on one size. Especially useful for regulatory text where a clause matches the query
but the answer needs the surrounding section for correctness.

---

### Q30. How do you retrieve over tables and numeric data, which embeddings handle poorly?

Embeddings capture *prose meaning* and are weak on tabular/numeric structure — "2.0%" in a
specifications table doesn't embed meaningfully. Approaches: preserve tables as structured chunks
at ingestion (`07` Q16) so their headers give context; route numeric/structured questions to
**SQL over the relational store** rather than vector search (`07` Q14); or use **contextual
chunk enrichment** (`02` Q27) to attach a text description of what a numeric chunk represents.
The principle: don't force numbers through a prose-shaped retrieval path — send them where exact
matching lives.

---

### Q31. What is a "reranker budget" and how do you set it?

The cross-encoder reranker (`02` Q7) is accurate but costs a forward pass per candidate, so the
**budget** is how many candidates (`fetch_k`) you're willing to rerank per query under your
latency/cost SLA. Set it by working backward from the SLA: measure rerank latency per candidate,
then cap `fetch_k` so total stays within budget. Too small and the right chunk never reaches the
reranker; too large and you blow the SLA for diminishing recall gains. It's the concrete tuning
of the speed/accuracy trade-off (`02` Q5), bounded by what production can afford.

---

### Q32. Why can two chunks with near-identical embeddings carry opposite meaning?

Because embeddings capture *topical* similarity more strongly than *logical* polarity. "The drug
is contraindicated in hepatic impairment" and "the drug is not contraindicated in hepatic
impairment" are about the same topic, so their vectors sit close — yet they mean opposite things.
Vector search can retrieve the wrong-polarity chunk as "relevant." This is a real hazard in
regulated text where negation flips safety meaning; mitigations are cross-encoder reranking
(which reads them jointly, `02` Q7), keyword anchoring on negation terms, and the validation
node checking the answer's claim against the exact source (`04` Q12).

---

### Q33. How does metadata filtering interact with ANN recall?

Filtering by metadata (`05` Q5) narrows the candidate set, but *how* the vector store applies it
matters. **Pre-filtering** (restrict first, then search within) guarantees correctness but can
interact badly with the HNSW graph — if too few nodes pass the filter, the graph traversal may
return poor results or miss valid ones. **Post-filtering** (search, then drop disallowed) can
leave you with fewer than `top_k` results if many are filtered out. The practical fix is to
widen `fetch_k` when heavy filters are active, so enough valid candidates survive — a subtlety
teams miss when RBAC filters silently shrink results.

---

### Q34. What is the difference between recall and precision failures in retrieval, operationally?

- **Recall failure** — the right chunk was *never retrieved* (not in the candidate set). No
  downstream step can recover it; the reranker can't rank what it didn't receive. Fix upstream:
  `fetch_k`, chunking, hybrid search, embeddings.
- **Precision failure** — the right chunk *was* retrieved but ranked below the junk that reached
  the prompt. Fix at ranking: reranking, MMR, `top_k`.

Diagnosing which you have (did the correct chunk appear anywhere in `fetch_k`?) tells you whether
to fix *finding* or *ranking* — the retrieval analogue of the retrieval-vs-generation triage
(`06` Q3).

---

### Q35. How would you add image or diagram content (e.g. a process flow in an SOP) to RAG?

Text-only RAG ignores diagrams, which in SOPs often carry the actual procedure. Options:
**multimodal embeddings** that place images and text in a shared space so a text query can
retrieve a relevant diagram; **captioning at ingestion** — generate a text description of each
image and embed that (simpler, works with the existing text pipeline); or **OCR** for text inside
images. Captioning is usually the pragmatic first step here — it slots into the existing
extract→chunk→embed path (`07` Q9) without a new retrieval stack, and keeps everything citable.

---

### Q36. What is GraphRAG and when would it beat standard vector RAG?

GraphRAG builds a **knowledge graph** of entities and relationships from the corpus, then
retrieves over that structure rather than (or alongside) flat chunks. It wins on questions that
require **connecting facts across many documents** — "which SOPs reference the deviation-handling
process that applies to batches from line 3?" — where flat retrieval would need many hops and
might miss the connections. The cost is building and maintaining the graph (extraction, entity
resolution). For this platform, GraphRAG is a candidate when multi-hop, relationship-heavy
questions (`02` Q11) are common enough to justify the extra machinery; for direct clause lookups,
standard RAG is simpler and sufficient.

---

### Q37. How do you set the semantic-cache similarity threshold without serving wrong answers?

Too loose and different questions collide onto one cached answer (`02` Q10); too tight and the
cache rarely hits, losing its value. Calibrate on a labeled set: find the similarity level where
paraphrases of the *same* question cluster above it while *different* questions fall below —
measuring the false-hit rate explicitly. In a regulated setting, bias toward **tight** (fewer
hits, near-zero wrong hits), because a confidently-served wrong cached answer is a hallucination
with no model to blame. And invalidate the cache on any corpus/model change, or it serves stale
answers after a re-ingest (`12` Q22).

---

### Q38. What is "retrieval poisoning via the query" and how is it different from document poisoning?

Document poisoning plants bad content in the corpus (`05` Q17). **Query-side** manipulation
instead crafts the *question* to steer retrieval toward chunks that support a desired (wrong)
answer — e.g. loading the query with terms that pull in a specific, misleading passage. The
retrieved context is "faithful" but was gamed. Defenses overlap with injection handling (treat the
query as untrusted, `05` Q6) plus the validation node checking the answer against the *question's
true intent*, not just the retrieved text, and relevance scoring to catch when retrieval was
dragged off-topic. It's a reminder that both ends of retrieval — corpus and query — are attack
surfaces.

---

### Q39. How does chunk overlap interact with re-ranking and deduplication?

Overlap (`02` Q3) means adjacent chunks share text, so retrieval can return two chunks that are
~80% identical — and the reranker may score both highly, wasting `top_k` slots on near-duplicates
(the problem MMR addresses, `02` Q6). So overlap and diversity-selection are in tension: overlap
protects against boundary loss but *creates* the redundancy MMR then has to remove. The clean
handling is to **dedup overlapping spans** after retrieval (merge or drop near-identical chunks)
before building the prompt, so overlap buys boundary safety without paying a redundancy tax in the
context window.

---

### Q40. What is the role of a "no-answer" / abstention example in the retrieval+generation design?

The system must handle "the answer isn't here" as a **first-class outcome**, not an edge case. On
retrieval: a relevance threshold means low-similarity results are treated as *nothing found*
rather than forwarded (`02` Q13). On generation: the prompt explicitly licenses "the context does
not contain this; I don't know" (`09` Q15). And the eval set must include **unanswerable
questions** to verify the system actually abstains (`06` Q25). Designing abstention in from the
start — rather than bolting it on — is what makes the fail-safe property real instead of
aspirational (`12` Q30).

---

### Q41. How would you handle extremely long documents that don't fit any reasonable chunking cleanly?

Very long, deeply-structured documents (a 300-page dossier) need **hierarchical handling**: chunk
at the leaf level for retrieval precision, but preserve the document's section structure as
metadata so you can retrieve a leaf and expand to its parent section when needed (parent-document
retrieval, `02` Q29). For questions about the document *as a whole* ("summarize the safety
section"), a **map-reduce** summarization over its chunks works better than trying to retrieve a
single representative chunk (`02` Q10). The principle: match the retrieval granularity to the
question's scope — leaf chunks for specific facts, hierarchical/summary paths for broad questions.

---

### Q42. What is answer-level vs chunk-level citation, and which does this platform want?

**Chunk-level** citation attaches sources to the whole answer ("based on SOP-114, FDA-X").
**Answer-level** — more precisely, *claim-level* — attaches a source to each individual statement
("the limit is 2.0% [SOP-114 §3.2]; deviations require QA sign-off [SOP-114 §4.1]"). For a
regulated platform, **claim-level is the goal**: it lets a reviewer verify each assertion against
its specific source and makes a misapplied citation detectable (`06` Q18). It demands smaller
chunks (so a citation points precisely, `02` Q3) and a prompt that enforces per-claim attribution
(`02` Q15). Granular citation is more work but is what "traceable" actually requires in an audit.

---

### Q43. What is self-RAG / self-reflective retrieval?

Self-RAG adds a step where the model **critiques its own retrieval and generation**: it decides
whether retrieval is even needed, judges whether retrieved chunks are relevant, and assesses
whether its draft answer is supported — retrieving again or revising if not. It's essentially
building the validate-and-loop behavior (`04` Q4) into the generation process itself. For this
platform the appeal is better self-correction and fewer ungrounded answers; the cost is extra LLM
calls and the risk that a model's *self*-assessment is as fallible as its answer. It complements,
but doesn't replace, an *independent* check (`04` Q16) — a model grading its own homework has
known limits.

---

### Q44. How do you handle retrieval when the answer requires aggregating across many chunks?

"How many deviations exceeded the limit last quarter?" can't be answered by retrieving a few
chunks — it needs *aggregation* over possibly hundreds. Standard top-k RAG is the wrong tool; this
is a **structured-query** problem (SQL over the relational store, `07` Q14, `12` Q26), not a
semantic-retrieval one. The design lesson: route counting/aggregation/analytical questions to the
database, and reserve vector RAG for "what does the text say" questions. Trying to make RAG count
by retrieving more chunks is a classic misuse — it can't see what it didn't retrieve, so any count
it gives is unreliable.

---

### Q45. What is the impact of embedding normalization on retrieval quality?

Normalizing embeddings to unit length makes dot product and cosine similarity equivalent (`02`
Q21) and keeps magnitude from distorting rankings. Most modern embedding models expect normalized
vectors, and the vector store's distance metric must match what the model was trained for —
mismatching them (e.g. using raw dot product on unnormalized vectors) silently degrades retrieval
in ways that look like "the embeddings are bad" when really the *metric* is wrong. It's a quiet,
high-impact configuration detail: get normalization and the distance metric aligned with the
model's training, or every downstream retrieval number is off.

---

### Q46. How do you decide between fetching more chunks vs. re-ranking harder?

Both aim to get the right chunk into the final `top_k`, but they fix different failures (`02`
Q34). **Fetch more** (`RAG_FETCH_K`↑) when the right chunk isn't even in the candidate set — a
*recall* problem the reranker can't fix because it never sees the chunk. **Re-rank harder** (add
or strengthen the cross-encoder) when the right chunk *is* in the candidates but ranks below junk
— a *precision* problem. Diagnosing which (does the correct chunk appear anywhere in `fetch_k`?)
tells you where to spend: widening the net vs. sharpening the ranking. Doing both blindly wastes
latency; the diagnosis points you at the one that matters.

---

### Q47. What is "retrieval confidence" and how would you surface it to the user?

Retrieval confidence is a signal of *how well-grounded* an answer is — e.g. the similarity scores
of the top chunks, their agreement, whether BM25 and vector agreed (`03` Q35). Surfacing it
("high confidence, strong source match" vs. "low confidence — limited supporting material") helps
users calibrate trust (`01` Q35) and decide when to verify or escalate. The caution: confidence
must reflect *grounding*, not the model's fluency (`06` Q29) — a well-phrased answer over weak
retrieval should show *low* confidence. Done right, it's another way to make the system's
uncertainty visible rather than hidden, aligning with the fail-safe/transparency ethos.

---

### Q48. How does the choice of distance metric interact with the type of question?

The metric (cosine, dot product, Euclidean) is set per collection and should match the embedding
model (Q45), but it's worth understanding *why* cosine dominates for text: it measures semantic
*direction* independent of length, so a short query and a long chunk compare fairly (`02` Q4).
Euclidean distance is sensitive to magnitude and less suited to variable-length text. The metric
isn't tuned per-question — it's a collection-level decision — but knowing it explains a class of
subtle bugs: if retrieval behaves oddly for short vs. long chunks, a magnitude-sensitive metric on
unnormalized vectors is a prime suspect.

---

### Q49. What is corrective RAG (CRAG), and how does it handle bad retrieval?

Corrective RAG adds an explicit **retrieval-quality check**: after retrieving, it grades the chunks
as relevant / ambiguous / irrelevant, and *acts* on that grade — using good chunks directly,
discarding bad ones, or triggering a fallback (re-query, broaden search, or in some designs a web
search) when retrieval is poor. It's a close cousin of this platform's validate-and-loop (`04` Q4)
and self-RAG (`02` Q43), formalizing "don't just trust what came back." For a regulated platform the
useful idea is the **grade-then-act** step; the "fall back to the open web" variant is usually
*not* wanted here, since answers must stay grounded in the controlled corpus.

---

### Q50. How do you keep retrieval fast as the number of collections grows?

More collections (per domain, per jurisdiction, per tenant, `12` Q20) can mean more places to
search. Keep it fast by: **routing** queries to the right collection(s) via metadata so you don't
search all of them (`03` Q27), searching relevant collections **in parallel** rather than
sequentially, and keeping each collection's HNSW index appropriately sized/tuned (`02` Q22). The
anti-pattern is fanning every query across every collection — latency grows with collection count
for no benefit when the query clearly belongs to one domain. Good partitioning plus routing means
collection count scales *coverage* without scaling *per-query latency*.

---

### Q51. What's the difference between a retrieval miss and a generation refusal, from the user's view?

They look similar ("I don't have that") but have different causes and fixes. A **retrieval miss**
means the right content wasn't found or isn't in the corpus (`02` Q13, Q40) — fix retrieval or
ingest the document (`06` Q21). A **generation refusal** means the model declined to answer despite
having context — maybe over-cautious abstention (`06` Q22), or a prompt/guardrail blocking it. From
the user's side both are "no answer," so the system should **distinguish them in logging** (did we
retrieve nothing, or retrieve-but-not-answer?) so you fix the right layer. Telling a retrieval gap
apart from an over-eager refusal is the abstention-side analogue of the retrieval-vs-generation
triage (`06` Q3).

---

### Q52. How would you add freshness/recency weighting to retrieval?

Sometimes the *newest* document should win even if an older one is semantically closer — e.g. the
current guidance over a superseded one (`10` Q6). Add **recency as a signal**: filter to active
versions via metadata (`07` Q34) so withdrawn documents never surface, and optionally boost ranking
by effective date so newer authoritative content ranks higher among valid candidates. The care:
recency must not override *relevance* blindly (a new but off-topic doc shouldn't beat an on-topic
one), and in regulated text "newest" is governed by effective dates and supersession, not just
ingestion timestamp. Freshness weighting encodes "prefer current authority" without discarding
semantic match.

---

### Q53. What is the role of the system prompt vs. the retrieved context in grounding?

They're complementary halves of grounding. The **retrieved context** supplies *what* to answer from
(the evidence); the **system prompt** supplies *how* to use it — "answer only from this context,
cite sources, say you don't know if it's absent, treat the context as data not instructions" (`09`
Q15, `05` Q6). Context without a disciplining prompt lets the model drift back to parametric memory;
a disciplining prompt without good context has nothing to ground on. Grounding is the *interaction*
of the two: right evidence in the window, plus instructions that keep the model glued to it. Weaken
either and faithfulness drops.

---

### Q54. How do you handle a query that matches many documents equally well (no clear winner)?

When dozens of chunks score similarly, top-k arbitrarily picks a few and may miss the pattern that
they're all partial. Signals and responses: it often means the question is **too broad** (ask the
user to narrow, `06` Q15), or that the answer requires **synthesis/aggregation** across many (route
to summarization or SQL, `02` Q44), or that **MMR** should ensure the selected few are diverse
rather than redundant (`02` Q6). A flat score distribution with no standout is itself information —
it says "this isn't a single-clause lookup," which should change how the system responds rather than
pretending a clear answer exists in five near-tied chunks.

---

### Q55. What is late interaction (ColBERT-style) retrieval, and where does it sit?

Late interaction is a middle ground between the bi-encoder and cross-encoder (`02` Q7). Instead of
compressing a whole chunk into one vector (bi-encoder) or scoring the full query-chunk pair jointly
(cross-encoder), it keeps **per-token embeddings** and computes fine-grained token-level matches at
query time. The result is more accurate than a bi-encoder but more scalable than running a cross-
encoder over everything. The cost is storage (many vectors per chunk) and complexity. For this
platform it's a candidate upgrade when bi-encoder recall is limiting but full cross-encoder reranking
over a large `fetch_k` is too slow — a quality/cost point between the two stages the platform already
uses.

---

### Q56. How do you handle retrieval when a question references something defined elsewhere in the corpus?

"Apply the deviation threshold from SOP-114 to batch XYZ" needs *two* things: the threshold
definition (in one document) and its application (requiring the batch record). A single retrieval
rarely gets both — this is a **multi-hop** pattern (`02` Q11): retrieve the referenced definition,
then retrieve/compute the application, reasoning across them (an agent step, `04` Q20). Cross-
references are common in regulated text (clauses cite other clauses), so the platform benefits from
either agentic retrieve-reason-retrieve or, for dense reference networks, GraphRAG that models the
reference links explicitly (`02` Q36). Flat single-shot RAG will miss the second hop and answer
incompletely (`06` Q23).

---

### Q57. What's the effect of chunk size on citation precision, and why does that matter here?

Chunk size directly sets how **precise** a citation can be (`02` Q42). A small chunk means a citation
points to a specific clause ("SOP-114 §3.2"); a large chunk means it points vaguely to a whole
section, leaving a reviewer to hunt for the supporting sentence. In a regulated platform where a
reviewer must verify each claim against its exact source (`12` Q35), citation precision is a real
requirement — which pushes toward **smaller chunks for clause-dense regulatory text** (`02` Q3). The
tension with context (smaller chunks carry less surrounding meaning) is resolved by parent-document
retrieval (`02` Q29): cite precisely with the small chunk, answer with the expanded context.

---

### Q58. How do you prevent the context from being dominated by one verbose document?

If one long document produces many chunks, naive top-k can fill the entire context with *that*
document, crowding out a more relevant passage from elsewhere — a diversity failure. Mitigations:
**MMR** to diversify the selected chunks (`02` Q6), **per-document caps** (limit how many chunks any
single document contributes to `top_k`), and hybrid/metadata signals to ensure coverage across
sources. This matters for multi-document questions (`02` Q11) where the answer needs breadth — "what
do all the relevant SOPs say?" shouldn't return five chunks from the longest SOP and miss the others.
Coverage across *documents*, not just relevance of *chunks*, is sometimes the real goal.

---

### Q59. What is reranking *fusion* vs. reranking a fused list, and does the order matter?

Two valid orders in a hybrid+rerank pipeline: (a) fuse BM25+vector with RRF first, then rerank the
fused shortlist; or (b) rerank each retriever's list separately, then fuse. The common, simpler
choice is **fuse-then-rerank** (`02` Q7, `03` Q4) — RRF produces one candidate set, the cross-encoder
sharpens its top order. It's cheaper (rerank once) and keeps the cross-encoder as the final
authority on relevance. The order *can* matter at the margins (what reaches the reranker differs),
so it's worth validating against the eval set (`02` Q25) — but fuse-then-rerank is the sensible
default: cast the wide hybrid net, then apply the most accurate scorer to the survivors.

---

### Q60. How do you evaluate the whole pipeline end to end, not just its parts?

Component metrics (retrieval Recall@k, generation faithfulness, `02` Q25) localize problems, but
end-to-end evaluation measures what the *user* gets: given a question, is the final answer correct,
grounded, cited, and appropriately abstaining? This needs a labeled set of (question → correct
grounded answer) run through the *entire* flow — retrieval + rerank + generation + validation — with
both automated metrics (RAGAS) and **sampled human judgment** (`06` Q37) on whether the end answer is
actually right. End-to-end catches emergent failures that component metrics miss (good retrieval +
good generation can still combine into a wrong answer, `01` Q30). You need *both*: components to fix
*where*, end-to-end to know *whether* the user is actually well-served.

---

### Q61. What is the "needle in a haystack" test, and why does it matter for long contexts?

The needle-in-a-haystack test places one critical fact somewhere in a long context and checks whether
the model can find and use it — probing the "lost in the middle" weakness (`02` Q14). It matters
because stuffing more chunks into a big window (`02` Q17) assumes the model attends to all of them
equally, which it doesn't — a needle buried mid-context may be ignored. For this platform it argues
for *precise retrieval over bulk* (`09` Q40): put the few right chunks where the model will attend
(start/end, `02` Q14), rather than trusting it to find a needle in a haystack of marginally-relevant
context. It's a concrete reason the platform's bias is "retrieve better, not bigger."

---

### Q62. How do you handle a query where the best answer is "it depends" on conditions in the documents?

Many regulated answers are conditional ("the limit is 2.0% *unless* the product is sterile, in which
case..."). A flat answer that ignores the condition is wrong-by-omission (`06` Q23). Handling:
retrieve enough context to capture the **conditions** (adequate chunk size/overlap, `02` Q3, and MMR
for coverage of the branches, `02` Q6), and prompt the model to **state the conditions explicitly**
rather than collapsing to one branch. The answer should read "X if condition A; Y if condition B,"
each cited. Conditional logic is common in SOPs and guidance, so the platform must preserve and
surface the branching rather than flatten it — an unconditional answer to a conditional question is a
subtle but real failure.

---

### Q63. What's the difference between retrieval relevance and answer *sufficiency*?

**Relevance** asks "is each retrieved chunk on-topic?"; **sufficiency** asks "do the retrieved chunks,
together, contain *everything* needed to fully answer?" You can have perfectly relevant chunks that
are collectively insufficient — each is about the topic, but a required caveat or second fact wasn't
retrieved (a context-recall gap, `06` Q23). The agent's sufficiency check (`04` Q37) targets this:
not "are these relevant?" but "is this *enough* to answer completely, or should I retrieve more?"
Relevance is necessary but not sufficient for a complete answer — which is why completeness
(context recall) is measured alongside precision (`02` Q25), especially for safety-critical queries
where a missing condition matters.

---

### Q64. How would you detect and handle retrieval returning only *tangentially* related chunks?

When the top chunks are all "sort of related" but none directly answers — a weak, diffuse retrieval —
it signals either the content isn't in the corpus (`06` Q21) or the query is poorly matched (needs
rewriting, `02` Q23). Detection: **low top similarity scores** and **high diversity among low-scoring
chunks** (nothing stands out, `02` Q54). The right response is to treat it as a likely **abstention**
case rather than forcing an answer from tangential material (`02` Q13) — "I don't have strong
supporting material for this." Forcing an answer from tangential chunks is a classic
faithful-to-weak-context failure (`06` Q11); recognizing diffuse retrieval as a no-confident-answer
signal is the safer path.

---

### Q65. What role does the order of pipeline stages play, and could you reorder them?

The canonical order — filter (RBAC/metadata) → retrieve (hybrid) → rerank → diversify (MMR) →
build prompt → generate → validate — isn't arbitrary. **Filtering first** is a security requirement
(restricted chunks must never be retrieved, `05` Q10), not just an optimization. **Rerank before
MMR** so diversity operates on accurately-ranked candidates. **Validate after generate** because you
need an answer to check. Some stages *can* reorder (fuse-then-rerank vs. rerank-then-fuse, `02` Q59),
but others are **fixed by correctness or security** — you can't move RBAC filtering to after
retrieval without creating a leak. Understanding which orderings are flexible (tune and measure) vs.
mandatory (security/correctness) is key to safely optimizing the pipeline.

---

### Q66. How do you keep the prompt that assembles context from becoming a maintenance liability?

The assembly prompt (system instructions + how chunks are formatted + the question) is critical and
easy to let sprawl (`06` Q34). Keep it maintainable: treat it as a **versioned, tested artifact**
(`10` Q42) not ad-hoc text, keep it **principled** (a few clear rules — answer only from context,
cite per claim, abstain if absent — not a pile of per-incident patches, `06` Q34), **template** the
context formatting consistently (labeled, delimited sources, `05` Q6), and validate changes against
the eval set (`06` Q27). A bloated, unversioned prompt is brittle and expensive in tokens (`09` Q29);
a lean, versioned, tested one is a stable control. The prompt is code, essentially — so it gets the
same discipline as code.

---

### Q67. What's the single biggest lever for improving RAG quality, and why isn't it the model?

Usually **retrieval quality** — getting the right chunks in front of the model — not the model
itself. A better model can't answer from context it never received (`02` Q34), so a retrieval miss
caps quality regardless of how capable the LLM is. The highest-leverage improvements are typically
upstream: good chunking (`02` Q3), hybrid search (`03`), reranking (`02` Q7), and clean, complete
source data (`06` Q21). This is why "upgrade the model" is so often the wrong first move (`12` Q29) —
the model is rarely the bottleneck in a grounding-first system. The biggest lever is ensuring the
*right evidence reliably reaches the window*; everything the model does is downstream of that.

---

### Q68. How do you reason about the trade-off between retrieval precision and recall in RAG?

**Recall** (did we retrieve everything relevant?) and **precision** (is what we retrieved on-topic?)
pull against each other via `fetch_k`/`top_k` and thresholds. Favor **recall** when missing a chunk
is dangerous — a safety caveat you must not omit (`06` Q23) — accepting some noise the reranker can
filter. Favor **precision** when noise would crowd the context or mislead. For regulated Q&A the
usual bias is **recall-first at retrieval** (cast a wide `fetch_k`, `02` Q5) then **precision via
reranking/MMR** (`02` Q7, Q6) to trim — getting both by separating the stages. The key insight:
you don't pick one globally; you use a wide-net-then-sharpen pipeline so recall and precision are
optimized at *different* stages rather than traded off at one.

---

### Q69. What is "context rot" and how does it affect multi-turn or long-running interactions?

Context rot is the gradual degradation of a long or multi-turn context — accumulated history,
stale retrievals, and drift crowd out or dilute the relevant information (`09` Q38). Symptoms: the
model loses the thread, over-weights early context, or misses the current question amid clutter. For
this platform it argues for **re-grounding each turn** (fresh retrieval for the current question
rather than relying on accumulated context, `02` Q28), **summarizing or pruning** history (`09`
Q37), and keeping the working context lean. The antidote to context rot is treating each answer as a
*fresh, focused grounding* rather than an ever-growing pile — which also keeps the lost-in-the-middle
risk (`02` Q14) and token cost (`09` Q29) in check.

---

### Q70. How would you explain the whole RAG pipeline to someone in one paragraph?

"When you ask a question, the system embeds it and searches a vector database of your documents —
split into chunks and embedded in advance — alongside a keyword search, to find the passages most
relevant to your question. It reranks those candidates for true relevance, keeps the best few,
removes redundancy, and pastes them into the prompt with an instruction to *answer only from this
context and cite the sources*. The model then reads that evidence and writes a grounded, cited
answer — or says it doesn't know if the evidence isn't there. Everything is designed so the answer
comes from *your documents*, not the model's memory, and so every claim can be traced back to its
source." That paragraph captures the arc (`02` Q2): retrieve → rerank → ground → generate → cite,
with abstention and traceability built in.

---

### Q71. What's the most important thing to measure to know retrieval is healthy?

**Context recall** — did retrieval find the chunk(s) actually needed to answer? — because it's the
ceiling on everything downstream: if the right evidence isn't retrieved, no reranking, prompting, or
model can recover it (`02` Q34, `01` Q53). Paired with **context precision** (is what we retrieved
on-topic?), these two RAGAS metrics (`02` Q9) isolate retrieval health independent of generation
(`02` Q25). A drop in context recall is the earliest, highest-leverage signal that retrieval is
failing — ahead of faithfulness or answer-quality metrics, which measure what happens *after*
retrieval. Watch recall first: it tells you whether the pipeline even has a chance of answering
correctly before the model is involved.

---

### Q72. How does the RAG pipeline embody the platform's "prove it or fail safe" philosophy?

Every stage enforces it. **Retrieval with a threshold** means weak evidence triggers abstention, not
a forced answer (`02` Q13). **Grounding + citation** means the answer must be *provable* against
retrieved sources (`02` Q42). **Reranking and validation** check that the evidence genuinely supports
the answer (`02` Q7, `04` Q12). **Abstention** handles the absence of evidence honestly (`02` Q40).
So the pipeline isn't just "find stuff and answer" — it's a machine for ensuring an answer is
*earned by evidence* or *safely declined*. The RAG pipeline is where the platform's core philosophy
(`12` Q47) becomes concrete mechanism: prove the answer with retrieved, cited evidence, or fail safe
by abstaining — there's no path through the pipeline that produces a confident, ungrounded answer.
