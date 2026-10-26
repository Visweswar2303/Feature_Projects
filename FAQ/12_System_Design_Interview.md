# 12 — System Design & Interview-Level Q&A

Research-level, end-to-end questions. Use these to prepare for a design review or interview.
Each ties back to how this platform is built.

---

### Q1. Design the full flow for a medical information request, HTTP call to response.

```
1. HTTPS POST /ask  { question, user }           → FastAPI (validate body, authenticate)
2. RBAC            → resolve user role; set allowed collections/metadata filters   (05)
3. Retrieve        → HYBRID search: BM25 + vector, fetch_k=20, MMR, top_k=5         (03,02)
4. Multi-agent     → CrewAI: retriever → reasoning → compliance reviewer → writer   (04)
5. Validate        → RAGAS faithfulness + citation check; loop/escalate if low      (06)
6. Answer          → GPT-4, low temperature, cited, context-only                    (09)
7. Guardrails      → PII/output scan before release                                 (05)
8. Audit log       → who/what/retrieved/answer/when                                 (10)
9. HTTPS response  → grounded, cited JSON answer
```

---

### Q2. How would you scale this to 10,000 concurrent users?

- **API**: multiple uvicorn workers behind a reverse proxy / load balancer; async routes.
- **Retrieval**: move BM25+vectors to a scalable backend (OpenSearch / managed vector DB)
  when ChromaDB-in-process is outgrown; add read replicas.
- **LLM**: request batching, **semantic caching** to cut repeat calls, rate limiting.
- **Agents**: host on **Agent Foundry** for managed, governed, scalable agent runtime.
- **Data**: Athena for heavy analytics so the transactional DBs aren't hammered.
- **Observability**: per-request tracing (LangSmith/LangFuse) to find bottlenecks.

---

### Q3. How do you know if the problem is retrieval accuracy or generation accuracy?

Measure them separately with RAGAS: **context precision/recall** isolate retrieval;
**faithfulness/answer relevance** isolate generation. Faithful-but-wrong = retrieval;
unfaithful-with-good-context = generation. This split drives every fix in `06`.

---

### Q4. What vector index does ChromaDB use — HNSW vs flat?

**HNSW** (Hierarchical Navigable Small World) — a graph index giving fast *approximate*
nearest-neighbor search, scaling far better than a flat (brute-force exact) scan. The
trade-off is approximate recall tuned by index parameters; acceptable because re-ranking
and hybrid search backstop it.

---

### Q5. Why hybrid search specifically for a pharma corpus? (one-paragraph answer)

Because pharma queries mix **exact identifiers** (batch numbers, CFR codes, INN names) with
**natural-language intent**. Pure vector search misses the literals; pure BM25 misses
paraphrase and synonyms. Fusing them with RRF gives both — and anchoring on exact IDs is a
patient-safety property, not just a quality nicety (see `03`).

---

### Q6. When do you choose multi-agent over a single agent? (design judgment)

Only when the task has **separable, specializable sub-tasks**: multi-domain questions,
draft-then-independent-review (separation of duties), or heavy multi-tool orchestration.
For a single retrieve-and-answer, multi-agent adds latency, cost, and failure surface for no
benefit. Escalate to it when the single agent can't ground an answer or the request spans
domains (full criteria in `04` Q5).

---

### Q7. A model upgrade (GPT-4 → newer) silently changed answers. How do you catch it?

The **RAGAS eval set in CI** (`06` Q8, `11` Q5): run it on the new model before shipping; a
faithfulness/relevance regression fails the build. Version the model id in the audit log so
you can attribute any behavior change to a specific model/version.

---

### Q8. What is the cold-start problem for a new ChromaDB collection and how do you solve it?

An empty collection returns nothing useful. Solve by **ingesting + embedding** the source
corpus before serving queries against it (`POST /ingest`), seeding dev with sample data
(`db/seeds/`), and gating the collection behind a readiness check so `/ask` doesn't answer
from an empty store.

---

### Q9. How would you A/B test two embedding models in production?

Route a fraction of traffic through each embedding model into parallel collections, log
RAGAS context metrics + user feedback per arm, and compare retrieval quality on the **same**
queries. Promote the winner; keep the audit log tagged with which arm served each answer.

---

### Q10. What's the single most important safety property of this platform?

**It fails safe.** When it cannot produce a grounded, cited, compliant answer, it abstains
and escalates to a human — rather than emitting a confident guess. Everything else
(hybrid retrieval, validation agents, audit logs, human-in-the-loop) exists to serve that
property, because in pharma a wrong confident answer is worse than no answer.

---

### Q11. How would you reduce p95 latency without hurting answer quality?

Attack the slowest stages first, measured via tracing:

- **Semantic cache** repeat/reworded questions → skip retrieval and the LLM entirely (`02` Q8).
- **Stream tokens** so *perceived* latency drops even if total time doesn't (`08` Q10).
- **Tune `fetch_k`/re-ranking** — a smaller candidate net re-ranked well beats a huge net.
- **Parallelize** BM25 and vector retrieval rather than running them in series (`03`).
- **Right-size context** — fewer, better chunks mean fewer tokens for the LLM to process (`09`).

The trap is cutting quality for speed (dropping re-ranking, slashing `top_k`); the eval set
guards against that — any latency change is validated against faithfulness before shipping.

---

### Q12. How would you estimate and control the cost per query?

Cost is dominated by **LLM tokens** (input context + output) and **embedding calls**. Estimate
= (tokens in + out) × model price + embedding price per query. Control levers, highest-impact
first: semantic caching (eliminates whole calls), retrieve-better-not-bigger to shrink context
(`09` Q14), lower `top_k` where recall allows, and rate limits/quotas to cap runaway usage
(`08` Q11). Report cost per query on a dashboard next to quality metrics so the trade-off stays
visible (`11` Q20).

---

### Q13. A clinician says "the system is wrong" but gives no details. How do you investigate?

You don't need details — the **audit log** is the investigation. Find their recent queries,
pull each record (question, retrieved chunk IDs + versions, model/settings, answer), and
replay. For each, ask the triage question: is the answer faithful to the retrieved chunks?
Faithful-but-wrong → retrieval fix; unfaithful → generation fix (`06` Q3/Q10). The reproducible
audit trail is exactly what turns a vague complaint into a classifiable, fixable case — and why
logging is a correctness feature, not just compliance (`06` Q16).

---

### Q14. How do you prevent one tenant/department from seeing another's data in a shared deployment?

**Isolation enforced before retrieval.** Every chunk carries department/classification
metadata, and the retrieval query is compiled with a `where` filter from the authenticated
user's role, so forbidden chunks are never retrieved (`05` Q5/Q10). For stronger isolation, use
separate collections per tenant. The principle: authorization at the data-access layer, not
post-hoc answer filtering — once restricted text enters the prompt it's already exposed.

---

### Q15. Design the ingestion path for 500,000 documents. What changes vs the demo?

The demo's in-process, synchronous ingestion won't scale. Changes:

- **Distributed processing** — PySpark to parallelize extract→chunk→embed across a cluster
  (`07` Q2), not one machine.
- **Batched embedding** — embed in large batches to amortize API calls and cost.
- **Scalable vector backend** — move from in-process ChromaDB toward a managed/clustered vector
  store when the corpus outgrows memory (`12` Q2).
- **Idempotent upserts** — re-running a failed job must not duplicate chunks (`07` Q13).
- **Lineage + checkpointing** — track progress so a 500k-doc run can resume, and every chunk
  traces to its source for audit (`07` Q12).
- **Quality gates** — extraction QA and dedup become essential at this scale (`07` Q13).

### Q16. How would you evaluate whether adding hybrid search actually helped?

Run a **controlled comparison on a fixed, labeled question set**: vector-only vs. hybrid,
measuring RAGAS **context recall/precision** (did hybrid retrieve the right chunks more often?)
and end-to-end faithfulness, plus latency and cost as guardrails. Pay special attention to the
query types hybrid should help most — those with exact identifiers (`03` Q2). If context recall
rises on identifier-heavy queries without hurting narrative queries or latency, hybrid earned
its place. Measure, don't assume — hybrid can hurt on pure-concept corpora (`03` Q12).

---

### Q17. What would you monitor in production, and what alerts would you set?

- **Quality** — faithfulness/relevance on a scheduled eval run; alert on a downward trend.
- **Abstention rate** — alert on a sharp rise (data/retrieval problem) or fall (over-answering).
- **Latency** — p50/p95 per stage; alert on SLA breach.
- **Cost** — per-query and daily spend; alert on anomalies (possible abuse or a loop, `04` Q8).
- **Errors** — 5xx rate, tool-call failures, injection-screen hits.
- **Feedback** — thumbs-down rate as a leading indicator before metrics move (`06` Q13).

The through-line: monitor the *safety property* (is it still failing safe and staying grounded?)
as much as uptime.

---

### Q18. If you could add only one thing to harden this platform for production, what and why?

**RBAC enforced before retrieval**, because it closes the highest-severity gap (information
disclosure of PII/proprietary data) and does so at the only robust point — the retrieval query,
before restricted text ever enters the prompt, cache, or log (`05` Q10). Grounding and audit
protect *correctness* and *traceability*; RBAC-before-retrieval protects *confidentiality*,
which in a pharma platform handling patient and proprietary data is the control with the
largest legal and ethical blast radius if missing.

---

### Q19. Walk through what happens when a hosted LLM provider has an outage mid-traffic.

The design must degrade, not fabricate. **Timeouts + circuit breaker** (`08` Q18) stop requests
hanging on the dead endpoint and return honest errors fast. `/search` can still serve retrieved
chunks even with the LLM down (partial function). The **semantic cache** (`02` Q8) continues
answering repeat questions. Critically, the fail-safe property holds: no request produces a
made-up answer because generation is unavailable — it returns "temporarily unavailable" and, for
queued workflows, retries when the provider recovers. A self-hosted fallback model (`09` Q20/Q22)
is the harder option for availability-critical deployments.

---

### Q20. How would you design the system to support multiple regulatory jurisdictions at once?

Treat **jurisdiction as first-class metadata** end to end: tag every chunk at ingestion (`07`
Q10), filter retrieval by the query's jurisdiction so a CDSCO question doesn't retrieve FDA-only
guidance (and vice versa), and let the agent flag when requirements *differ* across jurisdictions
rather than blending them (`02` Q20). Collections or metadata partitions keep jurisdictions
cleanly separated, RBAC can scope users to regions, and the audit log records which jurisdiction's
documents grounded each answer. The failure to avoid is silently mixing one region's rules into
another's answer.

---

### Q21. Design an evaluation harness that gives you confidence to ship a change.

Layers, all automated in CI (`11` Q15): a **labeled QA set** with known-correct answers and
supporting chunks; **retrieval metrics** (Recall@k, context precision/recall, `02` Q25) to catch
retrieval regressions; **generation metrics** (RAGAS faithfulness/relevance) to catch
hallucination regressions; **invariant assertions** ("never report an OOS batch as compliant,"
"no answer without a citation"); and **guardrail tests** (abstains on unanswerable, resists
injection, `04` Q25). A change ships only if metrics hold against baseline and invariants pass.
The harness turns "it seems fine" into "measured, gated, and reproducible."

---

### Q22. How do you decide what to cache, and what are the risks of each cache?

Three cacheable layers, each with a risk: **embeddings** (cache per document — safe, just avoid
re-embedding; invalidate on model change); **retrieval results** (cache per query — risk: stale
results after a re-ingest, so invalidate on corpus change); **semantic answer cache** (cache per
semantically-similar question — risk: a too-loose similarity threshold serves a *wrong* cached
answer to a *different* question, `02` Q10). The highest-value, highest-risk one is the semantic
answer cache — it must be disabled during evaluation (`02` Q10) and tuned conservatively, because
a confidently wrong cache hit is a hallucination with extra steps.

---

### Q23. A regulator asks you to explain why the AI gave a specific answer six months ago. Can you?

Yes — if the reproducibility design is live. Pull the **audit record** for that request: the
exact question, the document versions retrieved, the model id + temperature + prompt version, the
cited answer, and the human reviewer who approved it (`10` Q4, Q17). Because superseded documents
are retained, not deleted (`07` Q11, `10` Q11), you can reconstruct exactly what the system saw
*at that time*, even though the SOPs have since changed. This is the entire reason the platform
versions everything that touches an answer — a six-month-old answer must be as explainable as
today's.

---

### Q24. If the platform's answers are good but adoption is low, how do you diagnose it?

Good answers aren't enough if people don't trust or reach them. Diagnose across: **latency** (is
it too slow to fit the workflow? `12` Q11), **trust** (do users see citations and understand the
abstentions, or does it feel like a black box?), **coverage** (is their domain's corpus actually
ingested, or does it abstain on their real questions?), **access/UX friction**, and **the
abstention rate** (too-strict abstention feels useless, `06` Q22). The adoption metrics (`11`
Q20) plus user feedback localize it. Often the fix isn't model quality at all — it's latency,
coverage, or making the grounding/citations visible enough to earn trust.

---

### Q25. What single design decision most defines this platform's character?

**Grounding over generation** — the choice that the model answers *from retrieved, cited, access-
controlled documents* rather than from its own memory. Everything flows from it: RAG and hybrid
search exist to supply the grounding; the audit log records it; RBAC controls what can be
grounded against; abstention triggers when grounding is absent; compliance is satisfiable because
answers are traceable. A platform built on generation would be a chatbot that sometimes cites
sources; this one is a grounding engine that happens to use an LLM to phrase the result. That
inversion is the whole design.

---

### Q26. Design the system to answer a question that spans structured data *and* documents.

Example: "Did batch XYZ-2026-0147 exceed its deviation limit, and what does the SOP require if it
did?" The answer lives in two places. Design: the agent **decomposes** the question, calls an
**MCP/SQL tool** for the batch's exact numeric record from the relational store (`07` Q14), runs
**hybrid retrieval** for the governing SOP clause (`03`), then **reasons over both** — comparing
the live value to the limit and applying the retrieved procedure. Validation confirms the batch ID
matches exactly (`03` Q6) and the answer cites both the record and the SOP. This is the canonical
case where RAG alone is insufficient and tool-use + retrieval must combine (`04` Q6).

---

### Q27. How would you keep latency low while adding more safety checks?

Safety checks (validation, reviewer agent, guardrails) add latency, so you **parallelize and
tier**: run independent checks concurrently rather than in series, apply heavy checks (reviewer
agent, human review) **only to high-risk queries** (`04` Q27) while routine grounded answers take
the fast path, and use **cheap checks first** (relevance threshold, citation presence) to
short-circuit before expensive ones. Cache what's stable (`12` Q22). The goal is that safety scales
with *risk*, not uniformly — a low-risk factual lookup shouldn't pay the latency of the full
patient-facing review pipeline. Measure p95 per tier so you know the trade is holding.

---

### Q28. A new team wants onboarding — how do you add their domain without destabilizing existing ones?

Isolate the change: ingest their corpus into a **new collection** with its own metadata and RBAC
scope (`05` Q5), so existing collections and answers are untouched. Tune retrieval for their
content's character separately (`03` Q26). Add their eval cases to the eval set so their domain is
protected by CI (`06` Q27). Gate the new collection behind a readiness check (`12` Q8) so `/ask`
doesn't answer from it until it's verified. Because knowledge is external data, not baked into one
shared model (`01` Q16), domains are naturally isolated — onboarding is additive, and a problem in
the new domain can't corrupt the others.

---

### Q29. How do you decide between improving retrieval, the prompt, the model, or the data?

Diagnose first, then spend effort where the failure actually is — don't guess. The order:
**measure** whether failures are retrieval or generation (`06` Q3); if retrieval, check whether the
right content even exists and is clean (**data**, `06` Q21) before touching **retrieval**
parameters; if generation, try **prompt** and temperature before the expensive, committing move of
changing the **model** (`09` Q27) or fine-tuning (`09` Q10). The principle is *cheapest, most-
localized fix first, validated against the eval set*. Jumping straight to "use a bigger model" is
the common, costly mistake when the real problem was a stale document or a too-small `fetch_k`.

---

### Q30. If you had to cut the platform to its irreducible core, what stays?

Three things, because together they are the value: **grounded retrieval** (answer from the
documents, with citations — remove it and you have an ungrounded chatbot), the **fail-safe gate**
(abstain/escalate when you can't ground — remove it and you have a confident liar), and the
**audit trail** (reproducible record of every answer — remove it and you can't operate in a
regulated setting). Everything else — hybrid search, multi-agent, reranking, caching, Power BI —
is optimization or extension around that core. Grounding gives *correctness*, the gate gives
*safety*, the audit gives *accountability*: correctness, safety, and accountability are the
irreducible pharma requirements, and each maps to one of the three (`12` Q25).

---

### Q31. What are the hardest unsolved or still-risky parts of this architecture, honestly?

Being candid about residual risk: **prompt injection** is not fully solved — layered defenses
reduce it, but a sufficiently clever indirect injection remains a research-open threat (`05` Q15);
**faithful-but-wrong** answers (right process, wrong source or wrong question) are hard to catch
when every surface signal looks good (`06` Q18, `04` Q34); **evaluation** depends on a labeled
gold set whose quality bounds everything (`06` Q8); **data-in-use** protection at a hosted LLM is
a trust assumption, not a guarantee (`05` Q20); and **silent drift** from model/corpus changes
requires constant monitoring to catch (`06` Q13). The mature posture isn't claiming these are
solved — it's containing them with guardrails, human accountability, and the fail-safe default,
and being honest that "minimized and contained" is the real goal, not "eliminated" (`06` Q17).

---

### Q32. Design the system to serve both an interactive chat UI and a batch analytics job from the same core.

Two very different consumers, one core. The **interactive UI** needs low latency, streaming (`08`
Q10), and the fast/cached path (`12` Q27); the **batch job** (e.g. scoring thousands of documents
overnight) needs throughput, not latency, and runs via the async job pattern (`08` Q16) off the
hot path. Both call the *same* grounded-retrieval + validation + audit core (`12` Q30) — only the
*entry pattern* differs (sync streaming vs. async batch). Shared core guarantees consistent
answers and one audit story; separate entry paths and resource pools keep the batch job from
starving interactive users (`08` Q28). Design the core once; adapt the edges to each consumer.

---

### Q33. How would you introduce a new LLM provider as a fallback without fragmenting the system?

Put an **abstraction** between the platform and the LLM (`01` Q9) so provider choice is config, not
code — the rest of the system calls one interface. A fallback then means: on primary-provider
failure (`12` Q19), route to the secondary through the same interface. The hard parts are
*behavioral consistency* — different providers follow prompts and abstain differently (`09` Q27) —
so the fallback must be **validated against the eval set** too (`06` Q27), and the audit log must
record *which* provider served each answer (`12` Q7). A fallback improves availability but
introduces a second behavior to govern; the abstraction keeps it from fragmenting the codebase,
and the eval gate keeps it from fragmenting the *quality*.

---

### Q34. A stakeholder wants the system to "never say I don't know." How do you respond?

Push back, with reasoning. "Never abstain" means "always answer, even when ungrounded" — which is
precisely how you manufacture confident, fluent, wrong answers (`06` Q17), the most dangerous
failure in pharma. The abstention *is* the safety feature (`12` Q30). The constructive response:
reframe the goal as "reduce *unnecessary* abstentions" — improve coverage (ingest more, `01` Q29),
tune the threshold against data (`06` Q22), and make abstentions helpful ("I don't have this;
here's who to ask"). You raise the answer rate by making the system *able* to ground more
questions, never by forcing it to guess. Satisfy the intent (fewer dead-ends) without breaking
the safety property.

---

### Q35. How do you design for explainability so a non-technical reviewer trusts an answer?

Trust comes from *showing the work*, not asserting correctness. Design: surface the **citations
inline** with the claims they support (`02` Q42) so a reviewer can check each statement against its
source; show **document version/date** so currency is visible (`06` Q30); make **abstention
explicit** so "I don't know" is clearly distinguished from a confident answer (`12` Q34); and keep
the source text **one click away**. The reviewer shouldn't need to understand embeddings or
reranking — they need to see *which document says this, and verify it*. Explainability for the
end-user is about traceable grounding made visible, which is the same property the audit log
captures for compliance (`10` Q4).

---

### Q36. If you had to defend this architecture in a design review, what are the three strongest claims?

1. **It fails safe.** Uncertainty leads to abstention/escalation, never a confident guess — the
   right default when a wrong answer harms patients (`12` Q30, `06` Q17).
2. **It's grounded and traceable.** Every answer derives from retrieved, cited, versioned
   documents and is fully reproducible for audit (`01` Q3, `10` Q4) — correctness you can
   *demonstrate*, not just assert.
3. **It's governed end to end.** RBAC before retrieval, tamper-evident audit, change control,
   human accountability for decisions (`05`, `10`) — security and compliance are designed in, not
   bolted on.

Together they answer the only three questions that matter for a regulated AI system: *is it safe,
is it correct-and-provable, and is it controlled?* Speed, model choice, and features are
secondary — these three are the architecture's reason to exist (`12` Q25).

---

### Q37. Design the retrieval layer to support both strict exact-match and fuzzy semantic needs in one query.

This is the hybrid-search design question at the architecture level. The layer runs **BM25 and
vector retrieval in parallel** over shared chunks, fuses with RRF (`03` Q4), and returns a single
ranked list — exact identifiers surface via BM25's rare-token weighting (`03` Q22) while concepts
surface via embeddings. Add **metadata pre-filtering** (RBAC, jurisdiction) before scoring (`02`
Q33), **MMR** for diversity (`02` Q6), and a **cross-encoder rerank** on the fused shortlist (`02`
Q7). The design delivers both match types in one pass, with per-retriever signals preserved for
explainability (`03` Q40). It's the concrete realization of "real questions carry both a literal
and an intent" (`03` Q33).

---

### Q38. How would you design the system to let users give feedback that actually improves quality?

A feedback *loop*, not just a thumbs button. Design: capture feedback with the **full context**
(the audit record of that answer, `12` Q13), **route it to expert review** rather than auto-
applying it (`06` Q31), let experts confirm the correct grounded answer and add it to the **eval
set** (`06` Q27), then fix at the right layer and let the eval gate prevent regression (`06` Q27).
Close the loop by **telling users** when their feedback led to a fix (trust, adoption, `12` Q24).
The anti-pattern is feedback that vanishes into a database no one reviews, or feedback that
directly tunes behavior (teaching popularity over correctness, `06` Q31). Feedback → review → eval
set → fix is the pipeline.

---

### Q39. Design the audit/logging architecture to satisfy both debugging and compliance from one system.

They overlap but differ: debugging wants rich, detailed, possibly short-lived traces; compliance
wants tamper-evident, long-retained, access-controlled records (`05` Q7, `11` Q30). Design them as
**related but distinct tiers**: a compliance-grade **audit log** (hash-chained, WORM, who/what/
retrieved-versions/model/answer, long retention, `05` Q7) and an **observability layer** (metrics +
traces tied by correlation ID, `08` Q22, tunable retention, PII-scrubbed, `05` Q19). Both reference
chunks by **ID not full text** to limit exposure (`05` Q30). One correlation ID threads a request
through both, so a debugging investigation and a compliance replay can reference the same request.
Separate tiers, shared keys — each optimized for its purpose without compromising the other.

---

### Q40. How would you architect for graceful handling of every failure class, end to end?

Map each failure to a *safe* response (the fail-safe spine, `12` Q30): **retrieval finds nothing**
→ abstain (`02` Q40); **generation ungrounded** → validate-and-loop or escalate (`04` Q4);
**LLM provider down** → honest error / fallback (`12` Q19, Q33); **tool/backend down** → clear
error, never fabricate (`11` Q41); **auth/RBAC fails** → fail-secure/deny (`05` Q32); **component
restarts** → resume from checkpoint (`04` Q44); **saturation** → backpressure / `429` (`08` Q17);
**bad config** → fail at startup (`11` Q46). The unifying rule: every failure degrades toward
*safety and honesty*, never toward a confident guess or a silent bypass of a control. Designing
the failure modes deliberately — not just the happy path — is what makes "fail-safe" a property of
the whole system, not a slogan.

---

### Q41. If you rebuilt this platform from scratch knowing what you know, what would you keep and what would you reconsider?

**Keep** (the non-negotiables): grounding-over-generation, hybrid retrieval, the fail-safe
abstention default, tamper-evident audit, RBAC-before-retrieval, and the decision-support/human-
accountability framing (`12` Q25, Q36) — these are the architecture's spine and would survive any
rebuild. **Reconsider / decide earlier**: the embedding model and chunking strategy (expensive to
change later, `02` Q12), whether to invest in GraphRAG for relationship-heavy questions up front
(`02` Q36), the eval-set discipline from day one (it's the foundation everything rests on, `06`
Q32), and the scaling path for the stateful stores (`11` Q33). The lesson embedded here: the
*principles* are stable; the costly mistakes are the *early, hard-to-reverse technical choices*
made before measuring — so build the eval harness first and let it guide those choices.

---

### Q42. Design the system to answer "what changed between version 3 and version 5 of this SOP?"

A comparison/diff question across document versions. Design: retain **all versions** with version
metadata (`07` Q11, `10` Q11); retrieve the relevant sections of *both* named versions (a metadata-
scoped retrieval per version, not a single semantic search); then have the model **compare** the two
retrieved texts and report differences with citations to each version. This is a multi-hop/multi-
retrieval pattern (`02` Q11) where the "hops" are explicit versions rather than discovered on the
fly. It only works because superseded versions are retained, not deleted — which is exactly why the
platform keeps them (and why that retention is also a compliance requirement, `10` Q23).

---

### Q43. How would you design the system to serve 50 teams with different data access without 50 deployments?

Multi-tenancy within one deployment. Design: **metadata/collection partitioning** per team with
**RBAC-before-retrieval** so each team's queries only ever reach their permitted data (`05` Q5,
Q10), a **shared core** (retrieval, agents, audit) all teams use (`01` Q40), and **per-tenant
quotas/isolation** so one team's load doesn't starve others (`08` Q30). Stronger isolation (separate
collections or stores) for teams with strict separation needs (`12` Q14). One governed platform
serves many tenants because access is enforced at the *data layer* and resources are *fairly
shared* — far cheaper and more consistent than 50 deployments, each needing its own patching,
monitoring, and compliance story.

---

### Q44. Design the observability needed to answer "is the platform healthy?" in one glance.

A single dashboard answering the three questions that matter (`11` Q20): **is it working** (API
availability, p95 latency per path, error rate, `11` Q43), **is it trustworthy** (faithfulness
trend, abstention rate, human-escalation rate, `11` Q31), and **is it economical** (cost per query,
daily spend, cache hit rate, `12` Q12). Each tile has a threshold that drives alerting (`12` Q17).
The design insight is that an AI platform's health dashboard must blend **infra signals** (uptime,
latency) with **quality signals** (faithfulness, abstention) — because it can be perfectly available
while quietly answering worse (`11` Q31). "Healthy" here means responsive *and* trustworthy *and*
affordable, so all three must be visible at a glance.

---

### Q45. How would you design the platform to make adding a new regulatory jurisdiction a configuration task, not a rebuild?

Make jurisdiction **data and config, not code**. Ingest the new jurisdiction's documents into
collections tagged with its jurisdiction metadata (`07` Q34), scope retrieval and RBAC by
jurisdiction (`12` Q20), add its regulatory references and any jurisdiction-specific review rules as
configuration, address **data residency** if required (`10` Q21), and extend the eval set with
jurisdiction-specific cases (`06` Q27). Because the architecture is domain/jurisdiction-agnostic
(`01` Q24) and knowledge lives in data not weights (`01` Q16), a new jurisdiction plugs in through
ingestion + config + eval cases — no core rebuild. The design goal realized: the expensive,
hard-to-reverse parts (architecture) stay fixed; the variable parts (corpus, scope, references) are
configured.

---

### Q46. What's the end-to-end design that makes "every answer is defensible in an audit" true?

Trace the property through the whole flow: **RBAC-before-retrieval** ensures only permitted,
appropriate sources are used (`05` Q5); **grounding + claim-level citation** ties each statement to
a specific source version (`02` Q42); **validation** confirms the answer is supported before release
(`04` Q12); **versioned documents** mean the cited sources can be reconstructed as they were (`10`
Q11); and the **tamper-evident audit log** records question, retrieved versions, model/config,
answer, and reviewer per request (`05` Q7, `10` Q4). Any past answer can then be replayed and
justified from its record (`10` Q35). "Defensible in an audit" isn't one feature — it's an *emergent
property* of grounding + versioning + validation + immutable logging working together, which is why
each is non-negotiable (`12` Q30).

---

### Q47. If you had to summarize the entire platform's philosophy in one principle, what is it?

**Make the AI prove its answer, and fail safe when it can't.** Everything derives from that:
grounding so answers come from verifiable sources not model memory (`01` Q3); citations so each
claim is checkable (`02` Q42); validation and faithfulness scoring so unsupported answers are caught
(`04` Q12, `06` Q2); abstention and escalation so uncertainty leads to honesty not a guess (`06`
Q17); audit so every answer is reproducible (`10` Q4); and human accountability so a qualified
person owns regulated decisions (`10` Q14). A consumer chatbot optimizes for a fluent answer; this
platform optimizes for a *defensible* one, and prefers an honest "I don't know" to a confident
wrong. In a domain where wrong answers harm patients, "prove it or abstain" is the only philosophy
that's safe (`12` Q36).

---

### Q48. Design the system so a failed component never produces a *silently* wrong answer.

The goal: every failure is *visible*, never a quiet wrong answer. Design each stage to fail loudly
and safely — retrieval below threshold → explicit abstention, not weak context forwarded (`02` Q13);
generation ungrounded → validation blocks it (`04` Q12); a tool/LLM error → honest error, never a
fabricated fill-in (`08` Q36); RBAC failure → deny, not allow (`05` Q32); a cache or config problem
→ fail at the boundary (`11` Q46). Crucially, **log every failure** so "no answer" is distinguishable
from "wrong answer" in monitoring (`02` Q51). The anti-pattern this prevents is the silent failure —
a component degrading in a way that still yields a confident-looking answer. The architecture makes
failures *conspicuous and safe* rather than invisible and dangerous (`06` Q17).

---

### Q49. How would you design the platform to be auditable from day one rather than retrofitting it?

Retrofitting audit is painful and incomplete, so build it in from the start: make the **audit write
a mandatory final step** of every answer flow (not optional, not skippable, `05` Q7), version
**everything that affects an answer** from the beginning — documents, model, prompt, config (`10`
Q4) — thread a **correlation ID** through all components (`08` Q22), and store chunk **references not
just text** so retrieval is reconstructable (`05` Q30). Design the audit log as **tamper-evident**
(hash-chained) from day one rather than bolting integrity on later. Auditability is an *emergent
property* of these choices (`12` Q46), and they're far cheaper to make early than to retrofit — which
is why "build the audit trail first" belongs with "build the eval harness first" (`12` Q41) in the
day-one list.

---

### Q50. Design the escalation ladder: when does a query go from fast-path to agent to multi-agent to human?

A graduated ladder by difficulty and risk. **Fast path** (cache/simple RAG chain): direct, grounded,
single-domain questions (`04` Q52). **Single agent**: needs a decision, a tool, or a retrieve-reason-
retrieve loop (`04` Q1, Q20). **Multi-agent**: separable specialized sub-tasks or independent review
needed (`04` Q5). **Human**: ungroundable after agent attempts, safety/compliance-relevant output, or
unresolved ambiguity (`04` Q56, `10` Q27). Each rung escalates only when the one below can't handle it
— so cost and latency scale with genuine difficulty, not uniformly (`01` Q18). The ladder's top rung
is always a human for anything that needs *accountability* (`10` Q14); the lower rungs add
*capability*. Designing the escalation triggers explicitly is what makes the system both efficient
(cheap path for easy questions) and safe (hard/risky ones reach a human).

---

### Q51. How do you design for the reality that the LLM, embedder, and tools will all change over time?

Assume churn and insulate against it. Put an **abstraction** between the platform and each external
component (LLM, embedder, tools) so swaps are config, not rewrites (`01` Q9). Gate every change with
the **eval set** so you catch quality regressions before they ship (`06` Q27). **Version and log**
which components produced each answer (`10` Q4) so behavior changes are attributable (`12` Q7).
Pin versions where providers allow (`09` Q32) and treat changes as **change-controlled** events
(`10` Q25). The design stance: external components are *replaceable dependencies*, not fixed
foundations — so the architecture's stability comes from the *interfaces and the eval gate*, not from
any one model or tool staying constant. This is what lets the platform adopt a better model next year
without a rebuild (`12` Q33).

---

### Q52. If this platform is a success, what does that look like in measurable terms after a year?

Success is measurable across the three properties (`12` Q36). **Trust/quality**: a high, stable
grounding/faithfulness rate; an abstention rate that's low but non-zero (safe, not reckless or
useless); a low confirmed-wrong-answer rate with every incident captured as a regression test (`06`
Q27). **Adoption/value**: steady or growing usage across teams, measurable expert time saved net of
review (`01` Q38), and expert trust high enough that answers are used, not re-verified from scratch
(`01` Q35). **Governance**: a clean audit story — every answer reproducible, human review operating
and evidenced (`10` Q29), no uncontrolled changes. And crucially, **no safety incident** traceable to
an un-caught confident-wrong answer. Success isn't "most queries answered" — it's *trusted,
adopted, governed, and safe*, because an accurate platform nobody trusts, or a used one that isn't
safe, hasn't actually succeeded (`01` Q43).

---

### Q53. Design the system's response to "we need to add a completely new capability" (e.g. image understanding).

Add it **additively**, behind the existing architecture, without destabilizing what works. For image
understanding: add a **captioning/multimodal path at ingestion** so diagrams become retrievable (`02`
Q35), extend metadata, add eval cases for the new content type (`06` Q27), and keep the same
grounding/citation/audit spine (`12` Q46) so image-derived answers are as traceable as text ones.
Expose it through the stable API contract (`08` Q33), gate it behind readiness (`12` Q28), and roll
it out progressively (`11` Q55). The design principle: new capabilities plug into the *shared core*
(`01` Q40) and inherit its guarantees, rather than being bolted on as a parallel ungoverned path —
so "add a capability" means extending the platform, not forking it.

---

### Q54. How would you design the platform to degrade from full capability to a safe minimum under load or failure?

Graceful degradation tiers (`12` Q40): under heavy load or partial failure, shed the *expensive,
optional* capabilities first while preserving the *safe core*. Drop multi-agent workflows to single-
agent or plain RAG (`04` Q50); serve more from cache (`12` Q22); apply backpressure/`429` to protect
the healthy path (`08` Q17); if generation is down, offer retrieval-only (`08` Q44). Throughout, the
**non-negotiable floor** holds: never fabricate, always honor RBAC, always fail safe (`12` Q48). The
design makes capability *elastic* — it contracts toward the safe core under stress rather than
collapsing — so a degraded platform is still a *correct and safe* platform, just a less feature-rich
one. What you never degrade are the safety and security properties; what you shed is convenience.

---

### Q55. What's the design answer to "how do we trust this enough to let it influence real decisions?"

Trust is *engineered and evidenced*, not asserted. The design answer layers: **grounding** so answers
come from verifiable sources (`01` Q3); **citations** so humans verify each claim (`12` Q35);
**abstention** so it's honest about uncertainty (`06` Q17); **validation** catching ungrounded
answers (`04` Q12); **human accountability** for decisions (`10` Q14); **audit** making every answer
reproducible (`10` Q4); and **measured quality** demonstrated over time (`12` Q52). Trust comes from
the human being *able to verify* and the system *reliably failing safe* — not from the AI being
impressive. The honest framing to stakeholders: "you trust it the way you'd trust a diligent
assistant who always shows their sources and admits what they don't know — verify the important
things, and rely on it within those bounds" (`01` Q42, Q49).

---

### Q56. If you had 30 seconds to explain why this architecture is *right* for pharma specifically, what would you say?

"Pharma can't use an AI that confidently makes things up — a wrong answer can harm a patient and
fails an audit. So this platform is built to do the opposite of a chatbot: it answers only from your
own approved documents, cites every claim so a qualified person can verify it, refuses to guess when
it isn't sure, records everything so any answer can be reproduced for a regulator, and keeps a human
accountable for every regulated decision. It's fast like AI but safe like a controlled process —
grounded, traceable, and honest about its limits. That combination — speed *without* the
ungrounded-chatbot risk — is exactly what a regulated, high-stakes domain needs" (`12` Q47, Q49,
`01` Q49).

---

### Q57. What's the one-sentence test for whether any proposed change belongs in this platform?

**"Does it preserve — or strengthen — grounding, safety, and auditability, and is it justified by a
measured need?"** Any change that weakens grounding (answers drifting from sources), erodes the
fail-safe default (answering where it should abstain), or breaks auditability (an answer that can't
be reproduced) is wrong for this platform regardless of how clever or capable it is (`12` Q25, Q47).
And any change — even a good one — should be justified by *measured* need (an eval-set gap, a real
failure pattern), not speculation (`12` Q41), then shipped under change control (`10` Q18). That
single test — *protects the core properties, and earns its place with evidence* — is the filter
every feature, optimization, and model swap should pass, because it encodes everything the platform
exists to be.

---

### Q58. Walk through the complete lifecycle of a single answer, from question to audit record.

```
1. Question arrives → FastAPI validates, authenticates, resolves role          (08 Q5, 05 Q11)
2. RBAC builds a metadata filter so only permitted data is searchable           (05 Q10)
3. Hybrid retrieval (BM25 + vector) over permitted chunks → fetch_k candidates  (03 Q4)
4. Cross-encoder reranks → MMR diversifies → top_k chunks                        (02 Q7, Q6)
5. If best score < threshold → abstain ("no grounded answer")                   (02 Q13)
6. Build prompt: context + system instructions (answer only from context, cite) (02 Q53)
7. LLM generates a grounded, cited answer at low temperature                     (09 Q4)
8. Validation node: faithful? entity matches? grounded? If not → loop/escalate   (04 Q12)
9. Output guardrails: PII/secret scan before release                             (05 Q6)
10. Audit log (mandatory): who/what/retrieved-versions/model/answer/verdict      (10 Q4)
11. Response: cited answer + confidence/abstention flag + correlation ID         (08 Q29)
12. (If safety-relevant) human review before the answer is acted upon            (04 Q9)
```

Every stage either *advances toward a grounded answer* or *stops safely*, and every stage leaves an
auditable trace — which is how the platform's three properties (grounded, safe, auditable) become one
concrete flow (`12` Q46).

---

### Q59. What are the three or four hardest design decisions in this platform, and how were they resolved?

1. **Grounding vs. fine-tuning for knowledge** → grounding (RAG), for traceability, currency, access
   control, and no memorization leakage (`10` Q54, `09` Q10).
2. **How much agent autonomy** → bounded autonomy: free to reason within hard-coded safety/policy
   guardrails, fail-safe at the edges (`04` Q64).
3. **How strict to make abstention** → bias toward abstaining on uncertainty (fail safe), raising the
   answer rate via coverage/retrieval not by lowering the bar (`06` Q57, Q22).
4. **Single vs. multi-agent** → single by default, multi-agent only for genuine specialization or
   independent review (`04` Q5, Q58).

Each resolved the same way: toward *safety, traceability, and simplicity* over raw capability or
convenience — the recurring value judgment that defines the platform (`12` Q57).

---

### Q60. How does every major component map back to the platform's core philosophy?

| Component | Serves the philosophy by... |
|---|---|
| Hybrid retrieval (`03`) | supplying the *right evidence* to ground on, exact + semantic |
| Chunking/embeddings (`02`, `09`) | making evidence *findable* and citations *precise* |
| Reranking + MMR (`02`) | ensuring the *best, non-redundant* evidence reaches the model |
| Grounding prompt (`02` Q53) | keeping the answer *tied to evidence*, not memory |
| Validation node (`04` Q12) | *proving* the answer before release, or looping/escalating |
| Abstention (`06` Q17) | *failing safe* when evidence is absent |
| RBAC-before-retrieval (`05` Q10) | protecting *confidentiality* |
| Audit log (`10` Q4) | making every answer *reproducible* |
| Human-in-the-loop (`04` Q9) | keeping a human *accountable* |

Every component is an expression of **"answer from verifiable evidence, or fail safe — and make it
all traceable"** (`12` Q47). Nothing is there for its own sake; each piece serves grounding, safety,
or auditability (`12` Q30).

---

### Q61. What's the honest summary of what this platform is and isn't?

**It is**: a regulated-knowledge platform that answers natural-language questions from your own
approved documents — grounded, cited, verifiable, reproducible, and fail-safe — with a qualified
human accountable for decisions (`12` Q56). It accelerates document-heavy work while engineering down
the risks of ungrounded AI (`01` Q49). **It isn't**: an oracle, an autonomous decision-maker, a
replacement for experts, a system that can answer things not in its documents, or a magic fix for bad
data (`01` Q17, Q45). The honest framing is a *powerful, disciplined research-and-synthesis
assistant* — fast and tireless, always showing its sources, honest about its limits — operating
within controls that keep it safe for pharma. Overselling it (an oracle) invites misuse (`01` Q31);
understanding it accurately is what lets it be used well (`01` Q46).

---

### Q62. After everything, what is the one idea that, if a reader remembers nothing else, they should keep?

**In a regulated, high-stakes domain, an AI must earn every answer with verifiable evidence — or
safely decline — and a human stays accountable.** That single idea generates the entire platform:
grounding supplies the evidence, citations make it verifiable, retrieval/reranking find it,
validation proves it, abstention handles its absence, RBAC controls access to it, audit records it,
and human-in-the-loop keeps accountability (`12` Q47, Q60). A consumer chatbot optimizes for a
fluent answer; this platform optimizes for a *defensible* one and prefers an honest "I don't know" to
a confident guess (`06` Q17). If a reader keeps only one thing, keep this: **prove it or fail safe,
with a human accountable** — because where wrong answers harm patients, that is the only design
that's trustworthy (`12` Q56).
