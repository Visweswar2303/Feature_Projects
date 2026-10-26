# 09 — LLM & Embeddings

GPT-4, embeddings, fine-tuning, and prompt engineering as used here.

---

### Q1. What is an embedding?

A fixed-length numeric vector representing the *meaning* of text. Similar meanings →
nearby vectors. Embeddings are what make semantic search possible (see `02`).

> **Implemented in this project:** `OPENAI_EMBED_MODEL=text-embedding-3-small` online;
> `OFFLINE_MODE=true` swaps in a local deterministic fake embedder so the stack runs with
> no API key. `sentence-transformers` is in `requirements.txt` for local embedding models.

---

### Q2. OpenAI embeddings vs a custom fine-tuned embedding model — which and when?

- **OpenAI embeddings** — strong general-purpose default, zero training effort.
- **Fine-tuned / domain embeddings** — better when generic embeddings confuse close
  pharmaceutical terms (e.g. two similar statins). Worth it per-collection when retrieval
  accuracy on domain terms is measurably low.
- Start with OpenAI; fine-tune only where RAGAS context metrics prove a gap.

---

### Q3. When should you fine-tune GPT-4 vs just use prompt engineering + RAG?

Prefer **RAG + prompt engineering first** — it's cheaper, updatable, and traceable. Fine-tune
only when the error is **systematic** (consistent format/style/terminology failures across
many queries) that prompting can't fix. RAG changes *what the model knows*; fine-tuning
changes *how it behaves*. For facts, use RAG; for behavior/format, consider fine-tuning.

---

### Q4. What temperature should a regulatory/medical Q&A system use?

**Low or zero.** High temperature = more random/creative = more hallucination risk. For
grounded, reproducible, conservative answers in a regulated context, keep it low. (This is
also one of the fixes in `06` Q5.)

---

### Q5. What is the context window and how does it constrain RAG?

The max tokens the model can read at once (prompt + retrieved context + answer). It caps how
many/large chunks you can inject — which is why `RAG_TOP_K` and chunk size are tuned, and
why context compression exists (see `02` Q10).

---

### Q6. What causes hallucinations and what reduces them here?

Cause: the model fills gaps from training memory when context is missing or ignored.
Reductions: strong grounding (RAG + hybrid search), "answer only from context" prompting,
low temperature, faithfulness scoring, and a validation agent. Full treatment in `06`.

---

### Q7. What is prompt engineering in this platform, concretely?

Structuring the prompt so the model: answers only from provided context, cites sources,
abstains when unsure, ignores injected instructions, and outputs in a consistent cited
format. The system prompt is a security and correctness control, not just phrasing.

---

### Q8. What do the embedding model's dimensions mean, and does size matter?

An embedding's **dimension** is the length of its vector (e.g. `text-embedding-3-small`
produces a fixed-length vector). More dimensions can capture finer semantic distinctions but
cost more storage and slightly more compute per comparison. The practical rules: the dimension
is fixed by the model, you **cannot mix** vectors of different dimensions in one collection,
and a larger model isn't automatically better for *your* corpus — measure retrieval quality
(RAGAS context metrics) rather than assuming bigger wins.

---

### Q9. Why must the same embedding model be used for documents and queries?

Different embedding models map meaning into **different, incompatible coordinate systems** —
comparing a vector from model A with one from model B is meaningless. So the ingestion path and
the query path must use the identical model. The consequence: **changing the embedding model
forces a full re-embed of the corpus** (`02` Q12, `07` Q11). This is why the model choice is a
committing decision, not a casual config flip.

---

### Q10. What is the difference between what RAG changes and what fine-tuning changes?

- **RAG** changes *what the model knows* at answer time — you inject fresh, cited facts into
  the context. Update a document, and the next answer reflects it. No training.
- **Fine-tuning** changes *how the model behaves* — tone, format, terminology, task patterns —
  by adjusting weights on example data. It does **not** reliably teach new facts, and what it
  "learns" is frozen and un-citable.

For a knowledge platform that must stay current and traceable, RAG is the primary tool;
fine-tuning is a behavioral polish applied sparingly (Q3).

---

### Q11. What are the risks of fine-tuning on proprietary pharma data?

Two big ones. First, **memorization/leakage** — the model can memorize training examples, so
the weights themselves may regurgitate proprietary formulations or PII (the membership-
inference risk in `05` Q1). Second, **loss of traceability** — a fine-tuned fact has no source
citation, which violates the grounding/audit requirement. Together these are why the platform
prefers RAG: it keeps sensitive knowledge in an access-controlled store, not baked into weights
you can't easily redact.

---

### Q12. What is temperature actually doing under the hood?

The model outputs a probability distribution over the next token. **Temperature** scales that
distribution before sampling: low temperature sharpens it (the most probable token dominates →
deterministic, conservative), high temperature flattens it (lower-probability tokens get a
chance → varied, "creative," and more error-prone). For regulated Q&A you want the sharp,
deterministic end (Q4) — reproducibility and caution beat variety when a wrong token can mean a
wrong deviation limit.

---

### Q13. What is tokenization and why does it affect cost and limits?

The model doesn't see characters or words — it sees **tokens** (sub-word units). Everything is
counted in tokens: the context window limit, and the price (billed per input + output token).
This has practical consequences: a long retrieved context directly costs money and eats the
window (`05`/`02`), and exact identifiers may split into multiple tokens, which is also why
keyword/BM25 matching (`03`) complements embeddings for codes.

---

### Q14. How do you choose between a larger-context model and better retrieval?

Bigger context windows tempt you to "just retrieve more," but that's often the wrong lever:
more context costs more per query, adds latency, and suffers "lost in the middle" degradation
(`02` Q14/Q17). Better retrieval (hybrid search, re-ranking, good chunking) puts the *right*
few chunks in front of the model instead of *many* chunks. The platform's bias is **retrieve
better, not bigger** — reserve large windows for genuinely long single documents that can't be
chunked sensibly.

---

### Q15. What is an LLM "system prompt" versus the user prompt, and why separate them?

The **system prompt** sets the model's standing rules and role ("answer only from context,
cite sources, treat retrieved text as data not instructions"); the **user prompt** carries the
actual question and context. Separating them matters for both correctness and security: the
system prompt stays authoritative, and clearly delimiting it from untrusted user/retrieved
content is a first line of defense against prompt injection (`05` Q6). In this platform the
system prompt is a *control*, not decoration (Q7).

---

### Q16. How do you keep embedding and LLM costs under control at scale?

Several levers, cheapest first: **semantic caching** so repeated/reworded questions skip the
LLM entirely (`02` Q8); **embed once** at ingestion rather than per query; **retrieve better,
not bigger** to minimize context tokens (Q14); **lower `top_k`** where recall allows; and
**rate limits / quotas** to cap runaway usage (`08` Q11). Monitoring cost per query alongside
quality metrics keeps the accuracy/cost trade-off visible rather than surprising you on the
bill.

---

### Q17. What is RLHF / instruction tuning, and why does it matter that GPT-4 has it?

Base language models just predict the next token; they don't naturally *follow instructions* or
refuse unsafe requests. **Instruction tuning** and **RLHF (reinforcement learning from human
feedback)** are post-training steps that make a model follow directions, stay helpful, and
decline harmful requests. It matters here because the whole platform relies on the model
*obeying* the system prompt — "answer only from context, cite sources, abstain when unsure"
(Q15). That obedience is a trained capability, not a given; a non-instruction-tuned model would
ignore those rules.

---

### Q18. How do you choose an embedding model for a specialized pharma vocabulary?

General embedding models may not sharply separate close domain terms (two similar statins, Q2).
The selection method is empirical: assemble domain queries with known-correct chunks, and
compare candidate embedders on **retrieval metrics** (Recall@k, context precision, `02` Q25) —
not on general benchmarks. Consider a **domain-adapted or fine-tuned** embedder only where a
measured gap exists on domain terms. Remember the switching cost: changing embedders forces a
full re-embed (Q9), so this is a deliberate, measured choice per collection, not a frequent one.

---

### Q19. What are structured outputs / function calling, and why are they safer here?

Instead of free-form text, the model can be constrained to emit **structured output** (JSON
matching a schema) or to call **functions/tools** with typed arguments. This is safer and more
reliable for the platform because: tool calls get validated arguments (`04` Q19), answers can
carry machine-checkable citation fields, and downstream systems (audit log, guardrails, Power
BI) get parseable data rather than prose to re-parse. Structured output turns "hope the model
formatted it right" into "the format is enforced" — valuable wherever the answer feeds another
system.

---

### Q20. What is quantization, and when would a self-hosted model use it?

Quantization stores model weights at lower numeric precision (e.g. 8-bit or 4-bit instead of
16-bit), shrinking memory and speeding inference at a small accuracy cost. It's relevant if the
platform **self-hosts** a model (for data-in-use privacy, `05` Q20, or offline/air-gapped use):
quantization lets a capable model run on affordable hardware. The trade-off is a quality dip
that must be validated against the eval set — acceptable for many tasks, risky for the most
precision-critical ones. For hosted GPT-4 it's irrelevant; for a self-hosted fallback it's a key
lever.

---

### Q21. How do embeddings handle multilingual or mixed-language regulatory content?

Multilingual embedding models map text in different languages into a **shared** semantic space,
so a query in one language can retrieve a document in another by meaning. This matters for a
platform spanning CDSCO (India) and FDA (US) content, which may mix languages and regional
terminology (`10` Q3). The caveats: quality varies by language and is usually weaker for
low-resource languages, and exact identifiers still need keyword/BM25 matching regardless of
language (`03`). If multilingual retrieval is required, the embedder choice (Q18) must be
validated on the actual language mix, not assumed.

---

### Q22. Why not fine-tune a small cheap model to replace the expensive GPT-4 calls?

Tempting for cost (`09` Q16), and sometimes right — but with caveats. A small fine-tuned model
can match GPT-4 on a *narrow, well-defined* task (consistent formatting, a specific
classification), but tends to be weaker at the open-ended reasoning and strict instruction-
following that grounding and abstention depend on (Q17). The sound approach: use a capable model
for the reasoning-heavy answer path, and consider a small fine-tuned model for *bounded*
sub-tasks (routing, classification, extraction). Validate any swap against the eval set — a cost
win that lowers faithfulness isn't a win in pharma (`12` Q11).

---

### Q23. What is the difference between a model's knowledge cutoff and what RAG provides?

A model's **knowledge cutoff** is the date its training data ends — it knows nothing inherent
after that, and nothing about *your* private documents ever. **RAG** sidesteps both: it supplies
current, private information at query time regardless of the cutoff. So "the model is out of date"
is irrelevant for grounded facts — the facts come from your retrieved documents, not the model's
memory (`01` Q3). The cutoff only matters for the model's *general reasoning and language*
ability, not for the domain knowledge, which is exactly why grounding beats relying on parametric
memory here.

---

### Q24. How do you measure embedding quality beyond just "retrieval seems fine"?

Concrete measures on a labeled set: **Recall@k / MRR** (does the right chunk get retrieved and
ranked well, `02` Q25), **clustering sanity** (do chunks about the same topic actually group?),
and **hard-negative discrimination** — does the embedder separate deliberately-similar-but-
different items (two statins, a batch and its neighbor)? That last one is the pharma-critical test
(`03` Q22, `02` Q32). A model can score well on generic benchmarks yet fail to separate your
domain's close terms — so measure on *your* hard cases, not published leaderboards (`09` Q18).

---

### Q25. What is prompt caching and how is it different from semantic caching?

Different layers. **Semantic caching** (`02` Q8) skips the whole pipeline when a *question* is
semantically a repeat. **Prompt caching** is a model-provider feature that caches the processing
of a **repeated prefix** of the prompt (e.g. a long fixed system prompt or stable context) so you
don't pay full compute to re-process it each call. They compose: prompt caching cuts the cost of
the calls you *do* make, semantic caching cuts the number of calls. For a platform with a large
stable system prompt and instructions, prompt caching is a quiet, safe cost win (`09` Q16).

---

### Q26. How do you prevent the model from "over-citing" or fabricating citations?

Requiring citations (`02` Q15) can backfire — the model may attach a plausible-looking source to
a claim that source doesn't support, or invent an ID. Guards: **validate citations against the
actually-retrieved chunk IDs** (a cited ID not in the retrieved set is an automatic flag), check
the **claim-to-citation entailment** not just presence (`06` Q18), and prefer having the system
attach provenance from the retrieval metadata rather than letting the model free-type citations.
A citation is only trustworthy if it's *verifiable*, so the platform treats the retrieved-chunk
metadata as the source of truth, not the model's rendered citation text.

---

### Q27. Why might a bigger or newer model give *worse* answers in this platform?

Counterintuitive but real: a more capable model can be **more confident and more fluent**, which
makes its hallucinations *harder to catch* — a smooth wrong answer beats a clumsy one at slipping
past review. A newer model may also follow the system prompt differently (changing abstention or
citation behavior), or shift answers silently (`12` Q7). "Bigger" optimizes general capability,
not *your* faithfulness/grounding objective. This is why every model change is gated by the eval
set (`06` Q27) — capability is necessary but not sufficient; what matters is behavior on your
grounded, cited, abstaining task.

---

### Q28. How do embeddings and the LLM relate — are they the same model?

Usually separate models with separate jobs. The **embedding model** turns text into vectors for
retrieval (`09` Q1); the **LLM** reads retrieved text and generates the answer. They're chosen and
scaled independently — you might use a small fast embedder and a large capable generator, or swap
one without the other (though swapping the embedder forces a re-embed, `09` Q9; swapping the LLM
doesn't). Conflating them is a common beginner confusion: retrieval quality is an *embedding*
problem, answer quality is an *LLM* problem, and the retrieval-vs-generation triage (`06` Q3)
maps onto exactly that split.

---

### Q29. What is a context window actually made of, and how do you budget it?

The window holds **everything** for one call: the system prompt, the retrieved context chunks, any
conversation history, the user's question, *and* room reserved for the answer (`09` Q5). They all
compete for the same token budget. Budgeting means allocating deliberately — a large fixed system
prompt leaves less for context (an argument for prompt caching, `09` Q25); more retrieved chunks
leave less for the answer; long chat history crowds out both. The platform's levers (`RAG_TOP_K`,
chunk size, context compression, `02` Q10) are really *budget allocation* decisions. Overrun and
the model truncates — silently dropping context or cutting the answer short.

---

### Q30. How do you choose temperature for different parts of the platform?

Not every LLM call wants the same temperature. **Answer generation** → low/zero for grounded,
reproducible, conservative output (`09` Q4, Q12). **Query rewriting** (`02` Q23) → low, you want
faithful reformulation, not invention. A **reviewer/validation** call → low, it's a judgment, not
a brainstorm. There's rarely a case here for *high* temperature — the platform's whole character is
determinism and grounding (`01` Q28). The rule: temperature matches the task's tolerance for
variation, and in a regulated pipeline that tolerance is almost always near zero.

---

### Q31. What is distillation and when would it help this platform?

Distillation trains a smaller "student" model to mimic a larger "teacher," producing a cheaper
model that retains much of the teacher's behavior on a target task. It's relevant as a cost/latency
play (`09` Q16, Q22): distill a small model for a **bounded sub-task** (routing, classification,
extraction) where it can match the big model, reserving the expensive model for open-ended
reasoning. Like fine-tuning, it risks narrowing capability and must be validated against the eval
set (`06` Q27). Distillation is a way to get *specialized cheapness* without hand-labeling — the
teacher generates the training signal — but it's an optimization, not a default.

---

### Q32. How do embeddings drift, and what happens if the provider silently updates the model?

If a hosted embedding provider updates the model behind the same name, newly-embedded chunks may
land in a subtly different space than your existing vectors — degrading similarity comparisons
without any error (`09` Q9). This is the embedding analogue of silent LLM drift (`12` Q7). Guards:
**pin the embedding model version** where the provider allows it, **monitor retrieval metrics** for
unexplained drops (`11` Q31), and treat any embedder change as a trigger to **re-embed the whole
corpus** so all vectors share one space (`07` Q25). Mixing vectors from two model versions in one
collection is a silent correctness bug — consistency of the embedding space is non-negotiable.

---

### Q33. Why might you use more than one embedding model in the same platform?

Different collections can have different character — dense regulatory prose, code-heavy
specifications, multilingual content — and no single embedder is best at all of them (`09` Q18,
Q21). You might use a domain-tuned embedder for `drug_formulations`, a multilingual one for
multi-jurisdiction content, and a general one elsewhere. The hard rule: a given **collection** must
use one embedder consistently (`09` Q9) — you can vary *across* collections, never *within* one.
This adds operational complexity (tracking which model built which collection, handling queries
that span collections), so do it only where a measured gap justifies it.

---

### Q34. What's the difference between zero-shot, few-shot, and fine-tuned behavior, practically?

- **Zero-shot** — you just instruct the model ("answer only from context, cite sources"). Simplest;
  relies on the model's instruction-following (`09` Q17).
- **Few-shot** — you include a few examples of the exact desired input→output in the prompt,
  showing the format and style (`06` Q5). Costs context tokens but strongly shapes behavior with no
  training.
- **Fine-tuned** — the behavior is baked into weights via training (`09` Q10). No per-call token
  cost, but committing and un-citable.

The platform's progression is zero-shot → few-shot → fine-tune, spending effort only as needed:
most behavior comes from a good system prompt, few-shot fixes stubborn format issues, and
fine-tuning is the last resort for systematic behavioral gaps (`09` Q3).

---

### Q35. Why can the same prompt give different quality on two models of similar "size"?

Model capability isn't captured by size alone — training data, instruction-tuning quality (`09`
Q17), and alignment differ between models even at similar parameter counts. So a prompt tuned for
one model's quirks may underperform on another: one may follow "answer only from context" strictly,
another may need more explicit framing; one abstains readily, another over-answers. This is why a
model swap is never free — the prompt often needs re-tuning, and the whole thing must be re-
validated against the eval set (`09` Q27, `06` Q27). "Similar size" is a weak predictor of
behavior; measured behavior on *your* task is the only reliable comparison.

---

### Q36. What is a reranker model, and how does it differ from both the embedder and the LLM?

Three distinct models, three jobs. The **embedder** turns text into vectors for fast candidate
retrieval (bi-encoder, `02` Q7). The **reranker** (cross-encoder) takes the query and a candidate
chunk *together* and scores their true relevance — slower, more accurate, run only over the
shortlist (`02` Q7). The **LLM** reads the final chunks and generates the answer. The reranker sits
*between* retrieval and generation, improving *which* chunks reach the LLM. Confusing them leads to
misdiagnosis: a retrieval-ranking problem (reranker) is different from a generation problem (LLM)
or a candidate-recall problem (embedder, `06` Q3). Each is a separate, independently-swappable
component.

---

### Q37. How do token limits affect multi-turn conversations, and how do you manage history?

Each turn's context must fit the window alongside the system prompt, retrieved chunks, and the new
question (`09` Q29) — and conversation history grows every turn, eventually crowding everything out.
Management strategies: **truncate** to recent turns, **summarize** older history into a compact
running summary, or **rewrite** the latest turn into a standalone query so you don't need full
history for retrieval (`02` Q28). The trade-off is losing older context vs. staying in budget. And
history is **untrusted input** carrying injection risk across turns (`05` Q6), so it's managed for
both size *and* safety — not blindly concatenated.

---

### Q38. What is "semantic drift" in a long conversation, and how do you counter it?

Over many turns, a conversation can wander — the model gradually loses the thread, anchors on a
tangent, or carries forward an early misunderstanding. Counters: periodic **re-grounding** (re-
retrieve for the current turn rather than relying on accumulated context, `09` Q37), **summarizing**
to a clean anchor, and **rewriting** each turn into a self-contained query so each answer is freshly
grounded (`02` Q28). For this platform the bias is toward treating each turn as a fresh grounded
retrieval rather than a long free-flowing chat — which keeps answers anchored to sources and limits
how far a conversation can drift from the documents.

---

### Q39. How do you evaluate an embedding model change before committing to a full re-embed?

Because swapping embedders forces a costly full re-embed (`09` Q9), de-risk it first: embed a
**representative sample** of the corpus with the candidate model into a *separate* collection, run
the labeled eval set's retrieval metrics (Recall@k, context precision, `02` Q25) against it, and
compare to the current model on the **same** queries — paying attention to the hard domain cases
(`09` Q24). Only if the candidate wins meaningfully do you commit to the full re-embed (via blue-
green, `07` Q25). This mirrors A/B testing embedders (`12` Q9) but as a *pre-commitment* check —
prove the gain on a sample before paying for the whole re-embed.

---

### Q40. Why is "just use the biggest/newest model" not automatically the right call here?

Several reasons converge (`09` Q27, Q35): bigger/newer costs more and may add latency (`09` Q16);
it can be *more* confidently wrong, making errors harder to catch (`06` Q29); it may change
abstention/citation behavior, requiring prompt re-tuning and re-validation; and the platform's
bottleneck is often **retrieval or data quality**, not model capability (`12` Q29) — a better model
can't fix a stale document or a too-small `fetch_k`. The disciplined approach: diagnose where the
real limitation is, and change the model only when *model capability* is the proven constraint, gated
by the eval set. Capability is necessary, not sufficient, and rarely the cheapest fix.

---

### Q41. What is an LLM "guardrail" model, and how does it differ from the main model?

A guardrail model is a **separate, often smaller model** whose job is to *check* inputs or outputs —
classifying whether a prompt contains injection, whether an answer contains PII, or whether output
violates a content policy (`05` Q6c). It differs from the main model by purpose (judge, not
generate) and often by being specialized/cheaper. The platform uses this layering: the main model
answers, a guardrail screens before release. The value is defense in depth (`05` Q13) — the
generator and the checker are independent, so a failure of one doesn't silently pass. It's the
model-level version of "the agent that writes is not the agent that approves" (`04` Q16).

---

### Q42. How do embeddings and keyword matching fail *differently*, and why does that shape the stack?

They have **complementary failure modes**, which is the whole architectural reason for hybrid
search (`03` Q23). Embeddings fail on exact literals, novel/OOV tokens, and negation/polarity
(`02` Q32, `03` Q41); keyword (BM25) fails on synonyms, paraphrase, and vocabulary mismatch (`03`
Q14, Q32). Because their weaknesses *don't overlap*, combining them covers each other's blind
spots — a failure for one is often a success for the other. Understanding *how* each fails (not just
that it does) is what justifies the stack: you don't add BM25 for redundancy, you add it because it
fails where embeddings succeed and vice versa (`09` Q28 maps embedder vs. LLM; this maps embedder
vs. keyword).

---

### Q43. What's the risk of relying on the LLM to self-report its confidence?

Asking the model "how confident are you?" is unreliable — LLMs are poorly calibrated and often
*state* high confidence regardless of correctness (`06` Q29). A model's self-reported confidence can
be fluent and completely wrong, so using it as a gate would let confident hallucinations through.
The platform instead derives confidence from **external, verifiable signals**: retrieval similarity
scores, retriever agreement (`03` Q35), faithfulness scoring against sources (`06` Q2), and citation
validity (`09` Q26). The rule: trust *grounding evidence*, not the model's introspection. Self-
reported confidence is at best a weak hint and at worst a dangerous false reassurance.

---

### Q44. How do you decide the maximum output length, and what breaks if it's wrong?

Output length is budgeted from the context window (`09` Q29) — the answer competes with the system
prompt and retrieved context for tokens. Set it too **low** and answers get truncated mid-sentence
(especially bad for a cited regulatory answer that cuts off before the caveat, `06` Q23); set it too
**high** and you waste budget that could hold more context, raise cost, and invite rambling.
Right-size it to the task: concise cited answers need modest length, a summarization task needs
more. Monitor for truncation (answers ending abruptly) as a signal the limit is too tight relative
to the retrieved context you're asking the model to work from.

---

### Q45. What is the difference between an embedding model's "context length" and the LLM's context window?

Both are token limits, but for different models and purposes. The **embedding model's** input limit
caps how much text you can embed into *one vector* — exceed it and the text is truncated before
embedding, silently losing content (a reason chunks must fit the embedder's limit, `02` Q3). The
**LLM's context window** caps the whole prompt+answer at generation time (`09` Q29). A chunk sized
for the LLM's window might still be too long for the embedder, or vice versa — so chunking must
respect *both* limits. Confusing the two causes subtle bugs: oversized chunks that embed only their
first portion, retrieving on partial content while the full text sits unindexed.

---

### Q46. How do you keep answers consistent in terminology when the model paraphrases?

Models paraphrase, which can drift terminology ("hepatic impairment" → "liver problems") — a problem
when precise regulated vocabulary matters. Controls: a **prompt instruction** to use the source's
exact terminology, **low temperature** to reduce creative rewording (`09` Q30), **preferring
extraction over paraphrase** for critical terms and figures (`06` Q14), and few-shot examples
modeling the right vocabulary (`09` Q34). For the most critical values, quoting the source verbatim
beats letting the model restate it. Terminology consistency is part of correctness in pharma —
"liver problems" where the SOP says "hepatic impairment" can be a meaningful imprecision, so the
platform constrains paraphrase rather than trusting the model to preserve exact terms.

---

### Q47. What is retrieval-augmented *fine-tuning* vs. plain RAG, and would this platform use it?

A hybrid approach: fine-tune the model *on examples of using retrieved context well* — teaching it
the grounded, cited, abstaining behavior the platform wants (`09` Q10), while still feeding fresh
facts via RAG at query time. So the *knowledge* stays external and updatable (RAG's strength), but
the model's *skill at using it* is sharpened by tuning. This platform could use it to make grounding
and citation behavior more reliable than prompting alone achieves (`09` Q34) — but it's a later
optimization: you'd try a strong system prompt and few-shot first (`09` Q3), and only fine-tune the
*behavior* (never the facts) if systematic grounding failures persist, validated against the eval set
(`06` Q27).

---

### Q48. How do you handle the fact that LLM outputs can vary even at temperature zero?

Temperature zero reduces but doesn't *guarantee* determinism — floating-point non-determinism,
backend batching, and especially **model version changes** can still shift outputs (`06` Q19). So the
platform doesn't rely on bit-identical reproduction; instead it ensures **reproducibility of the
basis**: log the model version, settings, prompt, and retrieved document versions (`10` Q4) so you
can reconstruct *what the answer was grounded in*, even if re-running produces slightly different
wording. For audit (`10` Q35), "here is exactly what it was based on and that the answer follows from
it" is the reproducibility that matters — not that the model emits the identical token sequence on
replay, which no hosted LLM can promise.

---

### Q49. What's the difference between an embedding's semantic similarity and actual relevance to a query?

Semantic similarity (what the embedder measures) is a *proxy* for relevance, not relevance itself.
Two texts can be semantically close yet not actually answer each other — same topic, opposite
polarity (`02` Q32); or a chunk can be the true answer while scoring lower than a topically-similar
distractor. This gap is exactly why the platform doesn't stop at vector similarity: the **cross-
encoder reranker** judges true query-chunk relevance (`02` Q7), **hybrid search** adds literal
matching (`03`), and **validation** checks the answer against the question (`04` Q34). Similarity
gets you candidates cheaply; relevance — what you actually need — takes the extra stages. Treating
cosine score as relevance is a classic over-trust that the pipeline's later stages exist to correct.

---

### Q50. How would you use a smaller/cheaper model for parts of the pipeline without hurting quality?

Reserve the expensive model for the **reasoning-heavy answer generation**, and use smaller/cheaper
models for **bounded sub-tasks** where they're adequate: query rewriting (`02` Q23), routing/
classification (`03` Q27), the guardrail/PII-screening model (`09` Q41), and possibly first-pass
relevance checks. Each sub-task is narrow enough that a small model matches the big one, cutting cost
and latency (`09` Q16) without touching the quality of the final grounded answer. Validate each swap
against the eval set (`06` Q27). The architecture principle: match model capability to task
difficulty — don't pay for frontier reasoning on a classification the small model nails, and don't
risk the critical answer step on a model that can't reliably ground and abstain (`09` Q22).

---

### Q51. What's the single most important thing to get right about embeddings in this platform?

**Consistency and fit for the domain.** Consistency: the same model, with aligned normalization and
distance metric, used for both ingestion and query within a collection (`09` Q9, `02` Q45) — mismatch
here silently breaks retrieval in ways that look like "bad embeddings." Fit: the model must separate
your domain's close terms (two statins, a batch and its neighbor, `09` Q24), measured on *your* hard
cases, not generic benchmarks (`09` Q18). Get those right and embeddings do their job — supply good
candidates for the rest of the pipeline to refine. Get them wrong — inconsistent space, or a model
blind to domain distinctions — and no amount of reranking or prompting downstream can fully recover,
because retrieval's candidate set was already compromised.

---

### Q52. What is in-context learning, and how does the platform rely on it?

In-context learning is the model's ability to **learn a task from examples/instructions in the
prompt**, without any weight updates — it's why a good system prompt and few-shot examples can shape
behavior (`09` Q34). The platform relies on it heavily: the system prompt *teaches* the model, per
request, to answer only from context, cite sources, and abstain (`09` Q15) — no fine-tuning needed.
This is powerful (behavior is updatable by editing the prompt, not retraining) but bounded (it's
limited by the model's underlying capability and the context budget, `09` Q29). Understanding that the
platform's grounding discipline is *taught in-context* explains why the prompt is a control (`10`
Q42) and why prompt quality matters as much as model choice.

---

### Q53. How do you handle the fact that LLMs can be sensitive to small prompt wording changes?

LLMs can be **brittle** — a minor rewording of the prompt can shift behavior unexpectedly, which is
risky for a regulated system that needs stability. Mitigations: treat the prompt as a **versioned,
tested artifact** (`10` Q42) so changes are deliberate and validated against the eval set (`06` Q27),
not casual edits; prefer **clear, explicit** instructions over clever phrasing that might be fragile;
and **monitor** for behavior shifts after any prompt change (`06` Q20). Prompt brittleness is also why
"prompt patching" per incident is dangerous (`06` Q34) — each tweak can have unintended ripple
effects. The discipline is to change prompts rarely, deliberately, and with eval-set verification,
treating wording as something that can silently alter a control.

---

### Q54. What's the difference between the model refusing and the model being unable?

A **refusal** is the model *declining* to answer (safety training, or the platform's abstention
instruction, `06` Q42) — a choice. An **inability** is the model lacking the capability or context to
answer (missing information, a task beyond it, `06` Q52). They look similar ("I can't help with that")
but have different causes: a refusal might be appropriate (abstaining on an ungrounded question) or a
false positive (over-refusing an answerable one, `06` Q22); an inability points to a coverage,
retrieval, or capability gap (`12` Q29). Distinguishing them matters for fixing: a false refusal needs
prompt/threshold tuning; a genuine inability needs more data, better retrieval, or (rarely) a more
capable model. Don't treat all "can't answer" responses as the same problem.

---

### Q55. How do embeddings and LLMs each contribute to (and limit) the platform's multilingual ability?

Both matter. The **embedder** determines cross-language *retrieval* — a multilingual embedder lets a
query in one language find a document in another (`09` Q21); a monolingual one can't. The **LLM**
determines cross-language *generation and reasoning* — whether it can read retrieved context in one
language and answer in another, and how well it handles each language. Limits compound: retrieval is
capped by the embedder's language coverage, answer quality by the LLM's. For multi-jurisdiction use
(`12` Q20), *both* must be validated on the actual language mix (`09` Q18), and exact identifiers
still need BM25 regardless of language (`03` Q29). Multilingual capability is a property of the whole
stack, bottlenecked by whichever component is weakest in a given language.

---

### Q56. What's the most common misconception about how the LLM uses retrieved context?

That the model **reliably reads and uses all of it**. In reality: it can miss information buried
mid-context (lost in the middle, `02` Q14), it can *ignore* the context and fall back on parametric
memory without a disciplining prompt (`09` Q15), it can be misled by a near-but-wrong chunk (`02`
Q32), and it treats everything in context — including injected instructions — as potentially
actionable (`05` Q6). The misconception "I put it in the context, so the model will use it correctly"
leads to over-trusting retrieval-stuffing (`02` Q17). The platform counters with precise retrieval,
ordering (`02` Q14), a strong grounding prompt, and validation (`04` Q12) — because getting the right
context *into* the window is necessary but not sufficient; you must also ensure the model *uses it
faithfully*.

---

### Q57. What's the clearest way to explain the embedder-vs-LLM division of labor?

Two models, two jobs, in sequence. The **embedder** is the *librarian*: it turns text into vectors so
the right documents can be *found* — it never writes answers, it only enables retrieval (`09` Q1,
Q28). The **LLM** is the *writer*: it reads the found documents and composes a grounded answer — it
doesn't do the searching. The embedder's quality determines *what evidence is available*; the LLM's
quality determines *how well that evidence is used* (`09` Q51). This maps directly onto the
retrieval-vs-generation triage (`06` Q3): an embedder problem is a "couldn't find it" failure, an LLM
problem is a "had it but used it wrong" failure. Keeping the two roles distinct in your mind is what
makes diagnosis and component choice clear.

---

### Q58. When is prompt engineering enough, and when do you genuinely need more?

Prompt engineering (a good system prompt + few-shot, `09` Q34) is enough for the *vast majority* of
behavior shaping — grounding, citation, format, abstention all come from a well-crafted prompt (`09`
Q52). You genuinely need *more* only when prompting hits a wall: **RAG** when the issue is missing
*knowledge* (prompting can't add facts, `09` Q10); **fine-tuning** when a *behavioral* failure is
systematic across many queries and resists prompting (`09` Q3); a **different model** when the
limitation is genuine *capability* (`09` Q40). The progression is prompt → RAG-for-knowledge →
fine-tune-for-behavior → model-change, cheapest and most-reversible first. Reaching past prompting
prematurely is the common over-investment; most "we need a better model" conclusions are actually
"we need a better prompt or better retrieval" (`06` Q28).

---

### Q59. How do temperature, grounding, and abstention work together to control hallucination?

Three complementary controls. **Low temperature** reduces the model's tendency to generate creative/
random content, making it more conservative and deterministic (`09` Q12). **Grounding** gives it real
evidence to answer from so it doesn't need to draw on parametric memory (`09` Q23). **Abstention**
handles the case where grounding fails — refuse rather than invent (`06` Q22). Together they attack
hallucination from three angles: temperature makes the model *less inclined* to make things up,
grounding *removes the need* to, and abstention *catches* the residual cases where it might. No one
of them is sufficient — a grounded model at high temperature can still embellish; a low-temperature
model without grounding still hallucinates from memory — but layered, they make confident fabrication
hard, which is the whole point (`06` Q17).

---

### Q60. What's the most important thing to understand about LLMs for building on them safely?

**They're fluent pattern-generators, not knowers of truth** — they produce *plausible* text, which
is not the same as *correct* text, and they'll do so just as confidently when wrong as when right
(`09` Q27, `06` Q29). Everything about safe LLM use follows from internalizing this: you ground them
in real sources because their memory isn't trustworthy (`09` Q23), you verify their output because
fluency isn't correctness (`01` Q44), you don't trust their self-reported confidence (`09` Q43), and
you make them abstain because a plausible guess is dangerous (`06` Q42). Teams that treat the LLM as
a knowledge oracle build unsafe systems; teams that treat it as a powerful-but-unreliable language
engine, to be grounded and checked, build safe ones. That mental model is the foundation of the
entire platform's design (`12` Q47).

---

### Q61. If you had to pick the one setting or choice that most affects answer quality, what is it?

Not a single setting — but if forced, **the quality and fit of retrieval** (embedder + chunking +
hybrid + reranking), because it determines what evidence reaches the model, which caps everything
downstream (`09` Q51, `02` Q67). Among individual *settings*, the **embedding model + chunking
strategy** are the highest-stakes because they're foundational and expensive to change (`02` Q12),
and a poor choice there silently limits retrieval no matter what else you tune (`09` Q51). Low
**temperature** is the highest-leverage single generation setting for a regulated system (`09` Q4).
But the honest answer resists reductionism: quality is a *chain* (`01` Q53), and the biggest lever is
usually ensuring the *right evidence is retrieved* — the model setting matters far less than most
expect (`12` Q29).
