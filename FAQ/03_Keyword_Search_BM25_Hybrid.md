# 03 — Keyword Search, BM25 & Hybrid Retrieval

Why pure vector search is not enough for pharma, and how BM25 fixes it.

---

### Q1. What is BM25?

**BM25 ("Best Match 25")** is a classic keyword-ranking algorithm. It scores a document for
a query using three ideas:

1. **Term frequency (TF)** — the more a query word appears in a document, the higher the
   score, but with **saturation** (the 10th occurrence adds far less than the 2nd).
2. **Inverse document frequency (IDF)** — rare words ("teratogenicity") count for more than
   common words ("the").
3. **Length normalization** — long documents don't win just by being long.

It is **lexical**: it matches the *actual tokens*, not meaning. BM25 is the default ranking
function in search engines like Elasticsearch/OpenSearch and Lucene.

---

### Q2. Why do we need BM25 when we already have semantic (vector) search?

Because semantic search has a blind spot: it matches *meaning* and can **miss exact strings**.
In pharma those exact strings are the whole point:

- **Drug codes / batch numbers** — "Batch XYZ-2026-0147" is a literal token, not a concept.
  An embedding may happily return a *similar-looking* batch and be confidently wrong.
- **Regulatory codes** — "21 CFR 211.192", "ICH Q7", "SOP-114 §3.2".
- **Exact chemical / INN names** — "atorvastatin calcium" vs a semantically "near" statin.
- **Rare acronyms** the embedding model never saw during training.

BM25 nails exact tokens. Vector search nails paraphrase and intent. You want both.

---

### Q3. What is hybrid search?

Running **BM25 and vector search in parallel**, then **fusing** their result lists into one
ranking. A query like *"GMP deviation limit for batch XYZ-2026-0147"* gets:
- the exact batch record (BM25 wins on the literal ID), **and**
- the conceptual GMP-deviation guidance (vector wins on meaning).

Neither alone returns both. Hybrid does.

---

### Q4. How do you combine the two score lists? (RRF)

Scores aren't comparable (BM25 is unbounded; cosine is 0–1), so you don't add them directly.
The standard fusion is **Reciprocal Rank Fusion (RRF)** — it uses *rank position*, not raw
score:

```
score(doc) = Σ   1 / (k + rank_in_list_i)        # k ≈ 60, summed over each retriever list
```

A document ranked near the top in **either** list bubbles up; a document ranked high in
**both** wins decisively. RRF is simple, needs no tuning, and is robust to score scale.

> **Implemented in this project:** vector retrieval + MMR is already wired via
> `RAG_USE_MMR` / `RAG_FETCH_K` / `RAG_TOP_K`. Hybrid search adds a BM25 retriever over the
> same chunks and fuses with RRF. In LangChain this is `BM25Retriever` +
> `EnsembleRetriever` (or Chroma vector retriever + BM25 behind an ensemble). The BM25 index
> is built in-process over the ingested chunk text — no extra service required for the
> current scale; swap to OpenSearch if the corpus grows past memory.

---

### Q5. How do you weight BM25 vs vector in the hybrid?

With a weight per retriever (e.g. `EnsembleRetriever(weights=[0.4, 0.6])` — 40% BM25,
60% vector). Guidance:
- Corpus full of **codes, IDs, exact terms** → lean toward BM25 (0.5–0.6).
- Corpus of **narrative scientific text** → lean toward vector (0.6–0.7).
- Start at 50/50, then tune using RAGAS **context recall** on a labeled question set.

---

### Q6. Does hybrid search make the "wrong batch returned" problem go away?

It drastically reduces it, because BM25 anchors on the literal batch ID. But the final
safety net is still **validation in the agent** — confirming the retrieved batch ID exactly
matches the one in the question before answering. That check lives in the LangGraph
validation node (see `04`) and is also why wrong-answer handling (see `06`) matters.

---

### Q7. BM25 vs vector vs hybrid — quick comparison

| | BM25 (keyword) | Vector (semantic) | Hybrid |
|---|---|---|---|
| Matches | exact tokens | meaning / paraphrase | both |
| Great at | IDs, codes, rare terms | synonyms, intent, fuzzy wording | general pharma Q&A |
| Weak at | synonyms, reworded questions | exact strings, unseen acronyms | (covers each other) |
| Needs embeddings? | No | Yes | Yes |
| Cost | cheap | embedding call per query | both |

**Takeaway:** for a regulated corpus full of exact identifiers *and* natural-language
questions, **hybrid is the right default** in this platform.

---

### Q8. How does BM25's term-frequency saturation actually work?

Naive term frequency says "appears 10 times → 10× as relevant", which is wrong — a document
that says "deviation" 50 times isn't 25× more relevant than one that says it twice. BM25 uses
a **saturating function** controlled by a parameter `k1`: each additional occurrence adds
*less* than the previous one, approaching a ceiling. So the jump from 1→2 occurrences matters
a lot; 20→21 barely moves the score. This keeps keyword-stuffed or simply long documents from
dominating purely on repetition.

---

### Q9. What do the BM25 parameters `k1` and `b` control?

- **`k1`** (typically 1.2–2.0) — how fast term frequency saturates. Higher `k1` = TF keeps
  mattering longer; lower `k1` = saturates quickly.
- **`b`** (0–1, typically 0.75) — how strongly document length is normalized. `b=1` = full
  length penalty (long docs heavily discounted); `b=0` = ignore length entirely.

For short, uniform chunks (as in this platform), defaults are usually fine — the chunks are
already length-normalized by the chunking step, which reduces how much `b` matters.

---

### Q10. Why not just add BM25 and cosine scores together?

Because they live on **different scales**. Cosine similarity is bounded in roughly 0–1; BM25
is unbounded and can be 2 or 40 depending on corpus statistics. Add them and BM25 silently
dominates whenever its numbers happen to be large. You would have to normalize both to a
common scale per query — fragile and corpus-dependent. **RRF sidesteps this entirely** by
using *rank position* instead of raw score, so the scales never have to be reconciled.

---

### Q11. Why is `k ≈ 60` in the RRF formula?

The `k` in `1 / (k + rank)` is a **smoothing constant** that dampens how much the very top
ranks dominate. With a small `k`, rank 1 vs rank 2 is a huge score gap; with `k=60`, the gap
between adjacent ranks is gentler, so a document that is, say, rank 3 in both lists can still
beat a document that is rank 1 in only one list. 60 is the empirically robust default from
the original RRF paper — it rarely needs tuning, which is a large part of RRF's appeal.

---

### Q12. Can hybrid search ever do *worse* than vector search alone?

Yes, in two cases:

1. **Pure-concept queries with no literal anchors** — "what are the risks of hepatic
   impairment?" has no codes/IDs; BM25 contributes noise that can dilute the strong vector
   results. Here a vector-heavy weight (or BM25 off) is better.
2. **Badly weighted fusion** — if BM25 is over-weighted on a narrative corpus, keyword
   matches on common words crowd out semantically superior chunks.

The fix is weighting (Q5) tuned per corpus, and knowing that hybrid is a *default*, not a law.

---

### Q13. Does BM25 need embeddings or a GPU?

No. BM25 is pure statistics over token counts — no neural model, no embeddings, no GPU, and
it's extremely fast and cheap. That's a practical bonus: adding BM25 to a vector system costs
almost nothing computationally, which is why hybrid is nearly free to switch on at this
platform's scale.

> **Implemented in this project:** the BM25 index is built in-process over the same ingested
> chunk text the vector store uses — no separate service or hardware. At larger scale you'd
> move it to OpenSearch/Elasticsearch, which run BM25 natively.

---

### Q14. How does BM25 handle synonyms and reworded questions?

It doesn't — and that's the point of pairing it with vector search. BM25 matches literal
tokens, so "hepatic" and "liver" are *different* to it; a question using one word won't match
a document using the other. Vector search closes exactly that gap. The two retrievers have
**complementary blind spots**, which is the entire theoretical justification for hybrid: each
covers the other's weakness.

---

### Q15. What is tokenization and why does it matter for BM25?

BM25 scores *tokens*, so how you split text into tokens changes results. Decisions like
lowercasing, splitting on punctuation, and whether "SOP-114" stays one token or becomes
"SOP" + "114" directly affect whether an exact identifier matches. For a code-heavy pharma
corpus you generally want a tokenizer that **preserves identifiers** (doesn't shatter
"XYZ-2026-0147" into fragments), otherwise the exact-match advantage you added BM25 for is
lost.

---

### Q16. Should stop words and stemming be used?

- **Stop words** (removing "the", "of", "a") — mild benefit; BM25's IDF already down-weights
  them automatically, so aggressive stop-word removal is optional.
- **Stemming/lemmatization** (treating "deviating"/"deviation"/"deviations" as one) — helps
  recall on narrative text, but can be *harmful* on exact codes and INN names where you want
  literal matching. For a mixed pharma corpus, light stemming on prose and none on
  identifiers is the safe posture.

---

### Q17. How does hybrid search interact with metadata filtering?

Metadata filters (jurisdiction, product, collection) are applied *before or alongside*
scoring, narrowing the candidate set both retrievers operate over. This composes cleanly with
hybrid: you can say "only SOPs for the India jurisdiction" and *then* run BM25 + vector + RRF
within that subset. Filtering shrinks the search space (faster, more precise); hybrid ranks
what remains.

---

### Q18. If hybrid is better, why does the platform keep MMR in the vector path?

They solve different problems. Hybrid fixes **what gets retrieved** (exact + semantic
coverage). MMR fixes **redundancy among what was retrieved** (don't return five paraphrases).
You want both: hybrid to make sure the right chunks are *found*, MMR to make sure the final
`top_k` handed to the model is *diverse*. They stack rather than compete.

> **Implemented in this project:** `RAG_USE_MMR` governs diversity in the vector retriever;
> hybrid adds the BM25 retriever and RRF fusion on top. See `02_RAG_Pipeline.md` Q6 for MMR.

---

### Q19. How does BM25 behave as the corpus grows, and when does in-process stop working?

BM25's IDF depends on **corpus-wide** document-frequency statistics, so an in-process index
must hold those stats (and typically the token postings) in memory. At small scale that's fine
and fast. As the corpus grows, memory and rebuild time become the limit — and you want
incremental updates, concurrency, and persistence you don't get for free in-process. That's the
signal to move BM25 to **OpenSearch/Elasticsearch**, which run BM25 natively, persist the
index, and scale horizontally. The algorithm is identical; only the engine changes.

---

### Q20. Can the vector and keyword retrievers run over *different* chunking, and should they?

They can — BM25 sometimes benefits from larger or differently-tokenized units than the vector
retriever. But it adds complexity: two indexes, two chunk sets, harder debugging, and fusion
across non-aligned units. For this platform the pragmatic default is **shared chunks** so RRF
fuses comparable items and a retrieved result maps cleanly to one citable chunk. Diverging the
chunking is an optimization to reach for only if measurement shows one retriever is handicapped
by the shared chunk size.

---

### Q21. Why use RRF instead of training a learned fusion model?

A learned fusion (feed both retrievers' features into a model that predicts final rank) can
outperform RRF — but it needs labeled training data, a training/serving pipeline, and
retraining as the corpus drifts. **RRF needs none of that**: no training, one robust constant
(`k≈60`), and it's insensitive to score scale (Q10). For a platform where labeled data is
scarce and auditability/simplicity matter, RRF's "good enough with zero maintenance" is usually
the right engineering trade — reserve learned fusion for when you have the data and a measured
gap RRF can't close.

---

### Q22. How does hybrid search change the "wrong batch returned" failure mathematically?

Pure vector search can rank a *semantically similar* batch (XYZ-2026-0148) above the exact one
(XYZ-2026-0147) because their embeddings are near-identical — the embedding barely distinguishes
the trailing digit. BM25 treats "XYZ-2026-0147" as a near-unique rare token with high IDF, so
the exact match scores decisively higher in its list; RRF then lifts it. Hybrid doesn't
*guarantee* correctness — which is why the agent still validates the ID exactly (Q6) — but it
shifts the odds hard toward the literal match, and for patient safety that shift matters.

---

### Q23. What is sparse vs dense retrieval, and where does BM25 sit?

- **Sparse** — vectors with one dimension per vocabulary term, mostly zeros (a document
  "lights up" only the terms it contains). BM25 is the classic sparse method; matches are
  exact-term.
- **Dense** — fixed-length embeddings where every dimension is a learned feature; matches are
  by meaning.

Hybrid search is literally **sparse + dense fused**. Knowing the vocabulary matters because
newer "learned sparse" methods (e.g. SPLADE) sit between the two — term-based like BM25 but with
learned term weights and expansion — a credible future upgrade path from plain BM25.

---

### Q24. If you had to drop to a single retriever, which would you keep for this corpus?

It depends on the query mix, which is the honest answer. For a corpus where **exact identifiers
are safety-critical** (batch numbers, CFR codes), BM25's reliable literal matching is hard to
give up — a wrong batch is a patient-safety event. But for predominantly natural-language
clinical questions, vector search's synonym/paraphrase handling wins. Since real pharma traffic
is *both*, dropping either is a real loss — which is the whole argument for hybrid (`12` Q5).
Forced to choose, lean on the retriever that covers your highest-severity failure, then accept
the quality hit on the other.

---

### Q25. What is SPLADE / learned sparse retrieval, and why might it matter here?

SPLADE is a "learned sparse" method: like BM25 it produces term-based sparse vectors, but a
neural model **learns term weights and expands** each document with related terms it doesn't
literally contain (so "hepatic" can light up "liver"). It aims to keep BM25's exact-match
strength and interpretability while gaining some of vector search's synonym handling. For a
pharma corpus it's a credible upgrade path from plain BM25 — you'd get better recall on
reworded queries without losing literal-identifier matching — at the cost of a model in the
indexing path. Worth knowing as the middle ground between sparse and dense (`03` Q23).

---

### Q26. How do you evaluate whether the hybrid *weighting* is right, not just that hybrid helps?

Sweep the BM25/vector weight (`03` Q5) across a labeled question set and measure **context
recall/precision per query type** — identifier-heavy vs. narrative (`02` Q25). The right weight
is where identifier queries retrieve exact matches reliably *and* narrative queries keep their
semantic recall. A single global weight is a compromise; if the two query types want very
different weights, that's a signal to **route** (Q27) rather than pick one blend. Measure by
*segment*, not just overall average, or a win on one query type hides a loss on the other.

---

### Q27. Could you route queries to different retrievers instead of always fusing?

Yes — **query routing** classifies the question first and picks the retrieval strategy: a query
dominated by an exact identifier goes BM25-heavy (or BM25-only), a conceptual clinical question
goes vector-heavy, and genuinely mixed ones get balanced hybrid. This can beat a fixed fusion
weight because it adapts per query instead of compromising globally (Q26). The cost is a routing
step (a classifier or a cheap LLM call) and its own failure mode (misrouting). For many systems
fixed hybrid is simpler and good enough; routing earns its place when query types are distinct
and a single weight measurably underperforms on one of them.

---

### Q28. How does BM25 behave on very short vs very long chunks?

BM25's length normalization (`b`, `03` Q9) is designed for variable-length documents, but extreme
cases strain it. **Very short chunks** have few terms, so a single match dominates and scores can
be noisy. **Very long chunks** risk matching on scattered common terms rather than focused
relevance, and length normalization fights that. Since this platform's chunks are already
size-controlled and fairly uniform (`02` Q3), BM25 behaves well and `b`'s effect is muted — but
if you ever mix wildly different chunk sizes in one index, BM25 scoring becomes less reliable and
`b` needs attention.

---

### Q29. What happens to hybrid search when a query is in a different language than the documents?

BM25 breaks across languages — it matches literal tokens, so a query term won't match its
translation (`03` Q14). Vector search *can* bridge languages if the embedder is multilingual
(`09` Q21), placing a query and its cross-language document near each other. So in a multilingual
corpus, the vector arm carries cross-language recall while BM25 still anchors **language-agnostic
literals** — drug codes, CFR numbers, INN names are the same tokens in any language, which is
exactly where BM25 shines. Hybrid stays useful; you just lean on each arm for what it covers.

---

### Q30. Is there a risk that hybrid search makes results harder to explain or audit?

Slightly — fusing two rankings via RRF (`03` Q4) means "why did this chunk rank here?" has a
two-part answer (its BM25 rank + its vector rank + the fusion). But it's still **fully traceable**:
you can log each retriever's ranked list and the fused result, so an audit can see exactly why a
chunk surfaced. That's more explainable than a single opaque learned scorer, not less — another
quiet argument for RRF over learned fusion (`03` Q21). For a regulated platform, retrieval that
you can *explain* chunk-by-chunk is a feature, and hybrid preserves it.

---

### Q31. How do you tune BM25 for a corpus full of acronyms and abbreviations?

Pharma text is dense with acronyms (GMP, OOS, API — "active pharmaceutical ingredient," not the
software kind) that BM25 treats as literal tokens. Two problems: the *same* acronym may need to
match its expansion, and *different* things share an acronym. Handling: build a
**synonym/expansion map** so "OOS" and "out of specification" are indexed together, be careful
with tokenization so acronyms stay whole (`03` Q15), and lean on the **vector arm** for the
expansion-matching BM25 can't do alone (`03` Q14). The acronym problem is a strong argument for
hybrid — neither retriever handles it well solo, but together they cover it.

---

### Q32. What is the "vocabulary mismatch problem" and how does hybrid only partially solve it?

Vocabulary mismatch is when the user and the document describe the same thing with different words
("heart attack" vs. "myocardial infarction"). Vector search is *designed* to bridge this (`03`
Q14), so hybrid helps a lot — but only partially, because: BM25 still contributes nothing on the
mismatched terms (and can add noise), the embedder may not know rare domain synonyms it never saw
in training, and exact-identifier queries don't have a mismatch problem to solve. So hybrid
*reduces* vocabulary mismatch via its vector arm; fully solving it may need query expansion (`02`
Q23), a synonym map (Q31), or a domain-adapted embedder (`09` Q18).

---

### Q33. How do you handle a query that's mostly an exact ID with a little natural language?

"What's the status of batch XYZ-2026-0147 and its deviation handling?" mixes a high-value literal
with a conceptual ask — the archetypal hybrid case. BM25 locks onto the rare, high-IDF batch
token (`03` Q22) ensuring the exact record surfaces; the vector arm pulls the deviation-handling
concept. RRF fuses so *both* reach the prompt (`03` Q4). This is exactly why a global hybrid
weight (`03` Q5) is a reasonable default for real pharma traffic — most genuine questions carry
*both* an identifier and an intent, so you rarely want a retriever that handles only one.

---

### Q34. Can you weight RRF contributions per retriever, and when would you?

Plain RRF treats both lists equally (`03` Q4), but you can weight them — scaling each retriever's
reciprocal-rank contribution before summing — to lean toward BM25 or vector, analogous to the
ensemble weight (`03` Q5). You'd do this when one retriever is consistently more reliable for your
query mix but you still want the other's coverage. It keeps RRF's scale-independence (Q10) while
adding the tunability of weighted fusion. The caution is the same as any weight: tune it on a
labeled set per query segment (`03` Q26), or you optimize the average while hurting a segment.

---

### Q35. How do you detect that BM25 and vector search are *disagreeing* in a way that matters?

When the two retrievers' top results barely overlap, that disagreement is a *signal*, not just
noise: it often means the query is ambiguous, or one retriever found the exact literal while the
other found the concept (the healthy hybrid case), or the embedder is confused on a domain term.
Logging the per-retriever lists (Q30) lets you spot high-disagreement queries and investigate —
they're prime candidates for query routing (`03` Q27) or for the eval set. Agreement between
independent retrievers is weak evidence of a good result; stark disagreement is a flag worth
surfacing, especially on safety-critical queries.

---

### Q36. How does BM25 handle a multi-word exact phrase vs. the same words scattered?

Plain BM25 scores **individual terms**, so "out of specification" and a document containing
"out," "of," and "specification" scattered separately score similarly — it doesn't inherently
reward the words being *adjacent* or *in order*. For exact phrases that matter (a specific
clause, a product name), you add **phrase matching / n-grams** on top, or rely on the exact-
identifier behavior where rare tokens carry the weight (`03` Q22). Knowing this limitation matters
in pharma, where "not contraindicated" vs. "contraindicated" is a phrase-level distinction BM25's
bag-of-words view can blur — another place the vector arm and validation (`02` Q32) back it up.

---

### Q37. What is the cost of keeping two indexes (BM25 + vector) in sync as documents change?

Hybrid means every document update must hit **both** indexes (`03` Q20) — re-embed the chunk *and*
update the BM25 postings — or they drift out of sync, and a document could be findable by one
retriever but not the other. The operational cost: ingestion writes to two places, and both must
succeed (or roll back together) to stay consistent (`07` Q23). In-process BM25 rebuilds are cheap
at small scale; at larger scale with OpenSearch (`03` Q19) you coordinate two systems. The
simplification of sharing chunks (`03` Q20) helps, but keeping the two indexes consistent is a real
tax hybrid adds over single-retriever setups — worth it for the recall, but not free.

---

### Q38. How would you debug "BM25 returns nothing for a query that clearly has matching terms"?

Prime suspects, in order: **tokenization mismatch** — the query and documents tokenized
differently, so "SOP-114" became "SOP"+"114" in one but stayed whole in the other (`03` Q15);
**stop-word/stemming** stripped the term you're searching for (`03` Q16); **case sensitivity** if
lowercasing isn't consistent; or the term genuinely isn't in the indexed chunk text (an extraction
problem upstream, `07` Q9). The fix starts by inspecting *how the query and documents were
tokenized* — BM25 "returning nothing" almost always means the query tokens and indexed tokens
don't literally match, not that the algorithm failed. It's a preprocessing bug, not a ranking bug.

---

### Q39. When is pure vector search actually the *right* choice over hybrid here?

Hybrid is the default (`12` Q5), but pure vector wins when queries are **purely conceptual with no
literal anchors** and BM25 would only add noise (`03` Q12) — exploratory clinical questions,
"what are the risks of X," paraphrase-heavy natural language. If a collection's traffic is
overwhelmingly this kind (some scientific-literature use), the BM25 arm contributes little and
costs sync overhead (Q37). The honest position: hybrid is the right *default* because real pharma
traffic mixes literals and concepts, but a collection whose queries are measured to be
concept-dominated is a legitimate exception — decide by the query distribution, not dogma.

---

### Q40. How do you present hybrid-retrieved sources so a reviewer can trust the retrieval?

Transparency about *why* each chunk was retrieved builds trust (`01` Q35). For a reviewer, surface:
the retrieved chunks with their **source + version** (`02` Q42), and — where useful — *which
retriever* surfaced each and how strongly (the BM25 exact-match vs. the vector semantic-match
signal, `03` Q30). This lets a reviewer see "this exact batch record came from a literal ID match,
this guidance came from a semantic match" — explaining the retrieval in terms a non-specialist can
verify. Because RRF fusion is rank-based and traceable (`03` Q30), hybrid retrieval can be
explained chunk-by-chunk, which is exactly what a regulated reviewer needs.

---

### Q41. How does hybrid search behave for a brand-new acronym or code the embedder never saw?

An embedder can only represent tokens it learned; a brand-new drug code or internal acronym coined
after training is **out-of-vocabulary** — the vector arm maps it to something vague or wrong. This
is exactly where **BM25 saves the query**: it matches the literal token regardless of whether any
model ever "saw" it (`03` Q2). So for novel identifiers, hybrid effectively *becomes* BM25-driven —
the vector arm can't help, but the keyword arm nails the exact string. It's one of the strongest
arguments for keeping BM25 in a fast-moving pharma vocabulary: new codes appear constantly, and
embeddings always lag the real world while literal matching never does.

---

### Q42. Can you use hybrid search's two signals to *detect* a likely-wrong retrieval?

Yes — the relationship between the BM25 and vector results is diagnostic (`03` Q35). If BM25 found a
strong exact-ID match but the vector arm's top results are about a *different* entity, that
divergence can flag a possible wrong-entity situation (the "wrong batch" risk, `03` Q22) worth
extra validation. Conversely, strong agreement from two independent methods is mild corroboration.
This is a cheap secondary signal the fused ranking normally hides — exposing the per-retriever
lists (`03` Q30) lets the validation node (`04` Q12) use "the retrievers disagree about the entity"
as a reason to double-check before answering on a safety-critical query.

---

### Q43. How do you handle a corpus where the same term means different things in different contexts?

Polysemy — "API" as active pharmaceutical ingredient vs. application interface, "culture" as cell
culture vs. company culture. BM25 can't disambiguate (it matches the token), and the embedder
disambiguates *only if* enough surrounding context is in the chunk. Mitigations: **larger or
context-enriched chunks** so the sense is clear from neighbors (`02` Q27), **metadata/collection
scoping** so a query in the `drug_formulations` collection won't pull software-sense matches (`05`
Q5), and **query context** (a clinical query biases the embedder toward the clinical sense). Scoping
by collection is often the cleanest fix — it removes the wrong-domain sense from consideration
entirely rather than hoping ranking sorts it out.

---

### Q44. What's the simplest possible hybrid setup, and when is it enough?

The minimal hybrid: an in-process BM25 retriever and the existing vector retriever over the **same
chunks**, fused with **plain RRF** (equal weight, `k≈60`), no routing, no learned fusion (`03` Q4,
Q21). It's a small amount of code, needs no training or tuning, and captures most of hybrid's
benefit — exact-ID matching plus semantic recall. For this platform's current scale it's genuinely
*enough* (`03` Q4 implementation note). You reach for the more complex variants — weighted RRF
(`03` Q34), routing (`03` Q27), OpenSearch (`03` Q19), learned fusion — only when measurement shows
the simple setup leaving recall on the table. Start simple; complexity must earn its place.

---

### Q45. How do you know hybrid search is *worth the added complexity* for a given collection?

Measure, per collection, against a labeled set (`03` Q26): run vector-only vs. hybrid and compare
context recall/precision, segmented by query type (`02` Q25). Hybrid is worth it if it meaningfully
lifts recall on the identifier-heavy queries *without* hurting narrative queries or latency —
which it usually does for mixed pharma traffic (`03` Q33). If a collection's traffic is purely
conceptual (`03` Q39), hybrid's gain may not justify the two-index sync cost (`03` Q37). The
decision is empirical and per-collection, not global: the same platform can run hybrid on the
SOP/batch collections and vector-only on a pure-literature one, each justified by its own measured
query mix.

---

### Q46. How does BM25 scoring change as the corpus composition shifts over time?

BM25 depends on **corpus-wide statistics** — IDF is computed from how many documents contain each
term (`03` Q1). As the corpus grows or its composition shifts (a flood of new deviation documents),
those statistics change: a term that was rare (high IDF) can become common (low IDF), subtly
re-weighting rankings even for unchanged queries. Usually minor, but worth knowing when debugging
"retrieval got worse after a big ingest." Vector embeddings don't have this corpus-dependence (each
vector is computed independently), so a composition shift affects the BM25 arm more than the vector
arm — another reason the two behave differently (`09` Q42) and hybrid's balance can drift as the
corpus evolves.

---

### Q47. What's the simplest explanation of why vector search alone "returns the wrong batch"?

Embeddings capture *meaning*, and two batch IDs like "XYZ-2026-0147" and "XYZ-2026-0148" *mean*
almost the same thing to an embedder — they're both "a batch ID from 2026" — so their vectors sit
nearly on top of each other (`03` Q22, `02` Q32). Vector search can't reliably tell them apart,
so it may return the neighbor. BM25 treats each full ID as a distinct rare token, so the exact one
scores decisively higher. That's the one-sentence case for hybrid in pharma: **embeddings blur exact
identifiers; keyword matching keeps them sharp** — and in a safety context, returning the wrong batch
is not a quality nicety, it's a patient-safety failure (`12` Q5).

---

### Q48. How do you handle hybrid search when queries and documents use different notations for the same thing?

Pharma notation varies: "21 CFR 211.192" vs. "21CFR211.192" vs. "CFR 211.192," or "atorvastatin" vs.
"Lipitor." BM25 sees these as *different tokens* and won't match across them (`03` Q15); vector
search *may* bridge the drug-name case if the embedder learned the brand↔generic link (`03` Q14).
Robust handling: **normalize notation at ingestion and query time** (canonicalize CFR formatting,
strip inconsistent spacing/punctuation) so BM25 has a fair chance, plus a **synonym map** for known
brand/generic and acronym pairs (`03` Q31). Notation inconsistency is a silent recall killer — the
right document exists but can't be matched — so normalization is as important as the retrieval
algorithm itself.

---

### Q49. When would you store the same content in multiple collections, and how does that affect retrieval?

You might duplicate content across collections when it's legitimately relevant to multiple domains
or jurisdictions — but it's usually better to **tag one copy with multiple metadata values** than to
physically duplicate it, to avoid the dedup/consistency problems of copies (`07` Q36) and the risk
of versions drifting apart. If content *must* live in separate collections (hard tenant isolation,
`12` Q43), then cross-collection queries search each and merge results — which raises the "fast
across many collections" concern (`02` Q50). The default is one canonical copy, richly tagged, with
collections used for genuine isolation boundaries rather than as a convenience that multiplies the
same document.

---

### Q50. How do you keep hybrid retrieval explainable to an auditor, concretely?

For each answer, be able to show the auditor: the **query**, the **two retriever result lists** (BM25
and vector, with their ranks/scores), the **fused RRF ranking** (`03` Q4), the final **top-k chunks
with source + version** that reached the prompt (`02` Q42), and *which retriever surfaced each*
(`03` Q40). Because RRF is rank-based arithmetic, not an opaque learned model (`03` Q21), every step
is reconstructable. Logged in the audit trail (`10` Q4), this lets you answer "why did the system
retrieve *this* source for *this* answer?" — turning retrieval from a black box into an inspectable,
chunk-by-chunk record, which is exactly the standard a regulated audit holds it to.

---

### Q51. What's the relationship between hybrid search and the "wrong entity" validation in the agent?

They're layered defenses against the same failure (returning the wrong batch/drug, `03` Q22). Hybrid
search *reduces* the chance by anchoring on the exact identifier via BM25 (`03` Q47), but it doesn't
*guarantee* correctness — so the agent's validation node provides the final check, confirming the
identifier in the answer exactly matches the one asked about (`04` Q12). Defense in depth (`05` Q13):
hybrid makes the right retrieval *likely*, validation makes a wrong one *caught*. Neither alone is
sufficient for a patient-safety-critical property — which is why the platform uses both rather than
trusting retrieval to be perfect. Hybrid shifts the odds; validation closes the gap.

---

### Q52. How do you handle synonyms that are domain-specific and not in general embeddings?

General embedders may not know that an internal code name and an official INN refer to the same drug,
or that two internal abbreviations are synonymous (`03` Q31). Options: a **domain synonym/expansion
map** applied at index and query time so both terms match (helps BM25 and biases vector results), a
**domain-adapted embedder** fine-tuned to learn these equivalences (`09` Q18), or **query expansion**
that adds known synonyms before retrieval (`02` Q23). The synonym map is usually the cheapest, most
transparent, and most auditable (you can see exactly which terms are treated as equivalent) — fitting
a regulated setting where you want explainable behavior over a black-box learned mapping. Domain
synonymy is a known embedder weakness that the platform patches explicitly rather than hoping the
model learned it.

---

### Q53. When would BM25 *outperform* a strong modern embedder, and why keep it despite better embeddings?

BM25 outperforms on **exact, rare, literal tokens** — batch IDs, CFR codes, out-of-vocabulary terms,
newly-coined identifiers (`03` Q41) — precisely where embeddings blur near-identical strings (`03`
Q47). Better embedders narrow the gap on *semantics* but don't close it on *exact literals*, because
that's not what embeddings are for (`09` Q42). So "we upgraded to a great embedder, drop BM25" is a
mistake in a corpus full of exact identifiers: the embedder improvement helps synonym/paraphrase
recall but still can't reliably distinguish "0147" from "0148." Keep BM25 because its strength is
*orthogonal* to the embedder's — no embedding upgrade substitutes for literal matching where
literals carry safety meaning (`12` Q5).

---

### Q54. How do you tune hybrid search for a query mix that shifts over time?

Query mixes drift (a new workflow brings more identifier-heavy queries, say), and a static hybrid
weight (`03` Q5) tuned for the old mix may underperform. Keep it healthy by: **monitoring per-segment
retrieval metrics** (identifier vs. narrative, `03` Q26), **periodically re-tuning** the weight
against a refreshed labeled set drawn from recent traffic (`06` Q32), and considering **routing**
(`03` Q27) if the mix becomes bimodal enough that one weight can't serve both well. Treat the hybrid
weight as a *tunable that can drift out of calibration*, not a set-and-forget constant — the same way
the eval set must be refreshed from production (`11` Q51). Retrieval tuning is ongoing maintenance,
not a one-time setup.

---

### Q55. What's the simplest mental model for when hybrid beats each retriever alone?

Hybrid wins whenever a query has **both** a literal anchor and a semantic intent — which is most real
pharma questions (`03` Q33). Picture a 2×2: pure-literal queries (a bare batch ID) → BM25 alone is
fine; pure-concept queries (an open clinical question) → vector alone is fine; **mixed** queries (the
common case: "status of batch XYZ *and* its deviation handling") → hybrid clearly wins because each
retriever covers what the other misses (`09` Q42); and queries where you're *unsure* which → hybrid
is the safe default since it degrades gracefully to whichever arm is carrying the query. The model:
hybrid is the no-regret choice for a mixed, uncertain query stream — you only drop an arm when you've
*measured* that a collection's queries are reliably one-sided (`03` Q39).

---

### Q56. What's the one-paragraph case for hybrid search in this platform?

Pharma queries mix **exact identifiers** (batch numbers, CFR codes, INN names) that must match
literally, with **natural-language intent** that needs semantic understanding — and no single
retriever handles both. Pure vector search blurs near-identical identifiers and can return the wrong
batch (`03` Q47); pure BM25 misses synonyms and paraphrase (`03` Q14). Hybrid runs both and fuses
them with RRF (`03` Q4), so the exact batch surfaces via keyword matching *and* the relevant concept
surfaces via embeddings — and in a safety context, reliably matching the exact identifier isn't a
quality nicety, it's a patient-safety property (`12` Q5). Because the two retrievers have
complementary blind spots (`09` Q42), hybrid is the no-regret default for a corpus full of both
literals and prose.

---

### Q57. How do you keep BM25 and vector search genuinely complementary rather than redundant?

They stay complementary because they match on **fundamentally different things** — BM25 on literal
tokens, vectors on meaning (`03` Q23) — so for most queries each contributes something the other
can't. Redundancy would only appear if a query were purely one type (a bare identifier → BM25 does
everything; a pure concept → vectors do everything, `03` Q55), in which case the second retriever
adds little. You *keep* them complementary by using them on the mixed queries where both earn their
place (`03` Q33), and by routing or weighting if a collection's traffic skews heavily one way (`03`
Q27). The complementarity is inherent to the methods; the design job is applying hybrid where that
complementarity actually pays off and not forcing it where one retriever suffices.

---

### Q58. What would break if you removed BM25 and went vector-only?

You'd lose reliable matching on **exact literals**: batch IDs, CFR/ICH codes, SOP numbers, exact INN
names, and any newly-coined or out-of-vocabulary identifier the embedder never saw (`03` Q41). The
visible symptom would be the "wrong batch returned" class of failure returning (`03` Q47) — vector
search retrieving a *similar* identifier instead of the exact one, which in pharma is a
patient-safety risk (`12` Q5). Synonym/paraphrase recall would stay fine (that's the vector arm's
strength), so narrative queries wouldn't suffer — but identifier-heavy queries would degrade
precisely where correctness matters most. That asymmetric loss — fine on concepts, dangerous on
exact IDs — is exactly why BM25 stays despite excellent embeddings (`03` Q53).

---

### Q59. How does hybrid search interact with the validation and abstention logic?

Hybrid feeds *better candidates* into the downstream safety logic, and its two signals can *inform*
that logic. The validation node checks the answer's entity against the exact query (`04` Q12) —
hybrid makes the correct entity more likely to be present for validation to confirm (`03` Q51). The
per-retriever disagreement signal can flag likely-wrong retrievals for extra scrutiny (`03` Q42). And
when *both* retrievers return only weak matches, that's a strong **abstention** signal (`02` Q64) —
nothing relevant was found by either method. So hybrid isn't just about better retrieval; its richer
signals (what each arm found, how they agree) give the validation and abstention layers more to work
with than a single retriever's opaque score would.

---

### Q60. If you had to summarize keyword vs. semantic vs. hybrid in one line each, what would they be?

- **Keyword (BM25):** matches the exact words — unbeatable for identifiers and rare literals, blind
  to synonyms (`03` Q2).
- **Semantic (vector):** matches the meaning — great for paraphrase and intent, blurry on exact
  strings (`03` Q47).
- **Hybrid:** runs both and fuses them — covers each other's blind spots, the right default when
  queries mix literals and concepts (`03` Q56).

The through-line: keyword and semantic fail in *opposite* places (`09` Q42), so combining them gives
coverage neither has alone — which is why, for a regulated pharma corpus full of both exact
identifiers and natural-language questions, hybrid is the sound default and dropping an arm is a
measured exception, not a simplification (`03` Q55).
