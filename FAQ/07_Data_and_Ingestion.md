# 07 — Data & Ingestion

How enterprise data gets into the platform: PySpark, SSIS, SQL Server, Oracle, Athena.

---

### Q1. What is the ingestion pipeline's job?

Move data from enterprise sources (ERP, LIMS, manufacturing, QC, supply chain) into the
platform's two stores: **structured data → SQL Server/Oracle**, and **document text →
chunked, embedded, and loaded into ChromaDB** for RAG.

> **Implemented in this project:** `POST /ingest` handles document ingestion into ChromaDB;
> `services/ingestion/` holds the PySpark/SSIS jobs for structured data (per `README.md` §6).

---

### Q2. Why PySpark instead of pandas?

Pandas loads everything into one machine's memory. PySpark distributes the work across a
cluster, so it handles **large-scale** ERP/LIMS/manufacturing data that won't fit in RAM,
and parallelizes transformations. Use pandas for small/dev data; PySpark for production volume.

---

### Q3. What is SSIS and when do you use it over PySpark?

SSIS (SQL Server Integration Services) is Microsoft's ETL engine (`.dtsx` packages). Use it
for **structured, Windows/SQL-centric** integration — pulling from SQL-based ERP/LIMS into
SQL Server/Oracle. Use **PySpark** for big or unstructured transforms. They are
complementary (full detail in `EXTERNAL_TOOLS.md` §1).

---

### Q4. What is the difference between SSIS Control Flow and Data Flow?

- **Control Flow** = orchestration: which tasks run, in what order, with what conditions.
- **Data Flow** = the actual pipeline: source → transformations (lookup, convert, dedupe) →
  destination, streaming rows through in-memory buffers.

---

### Q5. What is AWS Athena and when would you query it instead of SQL Server?

Athena runs SQL directly over large datasets in object storage (S3) — serverless, pay per
query. Use it for **ad-hoc analytics over big historical/enterprise datasets** that don't
belong in the transactional SQL Server/Oracle databases. Power BI can connect to it for
reporting (see `11`).

---

### Q6. How is data quality and governance enforced during ingestion?

Validation and type-checking in the pipeline (reject malformed rows), deduplication,
lineage tracking (where each record came from), and the same RBAC/metadata tagging that
later powers access control at retrieval time (see `05` Q5). Governance is enforced *in the
pipeline*, not patched afterward.

---

### Q7. What are the main database tables?

Per `README.md` §7: `products`, `documents`, `batches`, `deviations`, `audit_log`, `users`.
The `documents` table links structured metadata to the document text that gets chunked into
ChromaDB — so a retrieved chunk can always be traced back to its source record.

---

### Q8. What is the difference between batch and streaming ingestion?

- **Batch** — process a large set of documents/records on a schedule (nightly ERP extract,
  bulk SOP load). Simple, efficient for volume, but data is only as fresh as the last run.
- **Streaming** — process records as they arrive (a new deviation logged in LIMS triggers
  immediate ingestion). Fresher, but more complex and costly to operate.

For a regulated knowledge platform, **batch is the sensible default** for documents (SOPs
don't change by the second), with streaming reserved for data where freshness is
operationally critical.

---

### Q9. How does a PDF or Word document become searchable chunks?

The document pipeline is: **extract → clean → chunk → embed → store**.

1. **Extract** text (and sometimes tables) from the source format (PDF/DOCX).
2. **Clean** — strip headers/footers, fix broken line-wrapping, normalize whitespace, so
   garbage doesn't pollute embeddings.
3. **Chunk** per the rules in `02` Q3 (size + overlap, tuned to the corpus).
4. **Embed** each chunk with the configured embedding model.
5. **Store** vector + text + metadata in the right ChromaDB collection.

Step 2 is the most-skipped and most-impactful: dirty extraction (e.g. page numbers mid-
sentence) silently degrades retrieval quality.

---

### Q10. What metadata should be attached to each chunk, and why?

At minimum: **source document ID, section/page, product, jurisdiction, department/
classification, and version/effective date.** Each earns its place:

- `source + section` → citation and traceability (`02` Q15, `10`).
- `department + classification` → RBAC filtering before retrieval (`05` Q5).
- `jurisdiction` → scope answers to the right regulatory region.
- `version + effective date` → retrieve only *active* documents and reproduce past answers.

Metadata is not optional decoration here — it's what makes retrieval secure, scoped, and
auditable.

---

### Q11. How do you handle updates when a source document changes?

Re-ingest **only the changed document**: re-chunk, re-embed, and *replace* its vectors
(upsert by document ID), rather than rebuilding the whole store. Crucially, the old version
should be **superseded, not silently deleted** — flagged inactive but retained — so audits can
reproduce what the system would have answered previously (a GxP requirement, see `10`). A full
rebuild is only needed when the embedding model or chunking strategy itself changes.

---

### Q12. What is data lineage and why does it matter in pharma?

Lineage is the recorded chain of *where each piece of data came from and how it was
transformed* — source system → ingestion job → table/collection → retrieved chunk → answer.
In a regulated setting you must be able to answer "where did this fact originate and was it
handled correctly?" during an audit. Lineage turns that from an archaeology project into a
lookup, and it underpins both trust and the ALCOA+ principles (`05` Q7).

---

### Q13. How do you keep bad data from poisoning retrieval?

Several gates in the pipeline:

- **Schema/type validation** — reject malformed rows at ingestion, don't store them.
- **Deduplication** — avoid the same SOP appearing five times (which would also skew retrieval
  and waste `top_k`).
- **Extraction QA** — sample-check that text extraction didn't mangle documents.
- **Injection screening** — flag documents containing imperative "ignore instructions" style
  text before they enter the store (the indirect-injection defense from `05` Q6).

Governance is enforced *in the pipeline*, because a bad document, once embedded, silently
corrupts every future answer that retrieves it.

---

### Q14. Why keep structured data in SQL *and* document text in ChromaDB — why not one store?

They answer different question types. **Structured data** (batch numbers, deviation values,
inventory) is best queried with exact, relational SQL — precise filters, joins, aggregates.
**Document text** (SOPs, guidance, literature) needs *semantic* retrieval, which is ChromaDB's
job. Forcing narrative into SQL loses meaning-based search; forcing exact numeric records into
a vector store loses precision. The `documents` table links the two so an answer can combine a
retrieved clause with an exact batch record.

---

### Q15. How is ingestion tested without the real enterprise systems?

Using **offline / fixture data**: small sample documents and synthetic records that exercise
the full extract→chunk→embed→store path deterministically, with `OFFLINE_MODE` swapping the
real embedder for a local one (`01` Q13, `09`). This makes ingestion reproducible in CI
without credentials to ERP/LIMS or an OpenAI key — essential for a testable, air-gappable
pipeline.

---

### Q16. How do you extract meaning from tables and structured layouts in documents?

Plain text extraction destroys tables — rows and columns collapse into a jumble, and a
deviation-limits table becomes unreadable noise. Better approaches: detect tables during
extraction and preserve them as markdown/HTML so structure survives, or extract tables
separately and store them as their own chunks with clear headers. For documents where tables
carry critical values (specifications, limits), this matters a lot — a mangled table silently
produces wrong numeric answers (`06` Q14). Layout-aware extraction is often the difference
between a usable and a useless pharma corpus.

---

### Q17. What is idempotency in ingestion and why does it matter?

An idempotent ingestion means running the same document through twice produces the **same end
state** — not duplicate chunks. This is achieved by upserting on a stable document/chunk ID
rather than blindly appending. It matters because ingestion jobs fail and get retried, and
without idempotency a retry doubles the document in the store — which skews retrieval (the same
chunk returned twice, crowding `top_k`) and wastes space. At scale (`12` Q15), idempotent
upserts with checkpointing are what let a failed 500k-doc run resume safely.

---

### Q18. How do you decide chunk size empirically rather than by rule of thumb?

The rules of thumb (`02` Q3) are a starting point; the empirical method is to build a labeled
question set and **sweep chunk sizes**, measuring retrieval quality (Recall@k, context
precision/recall, `02` Q25) at each. Too small and answers get truncated across boundaries; too
large and embeddings dilute. The optimum differs by corpus — clause-dense SOPs favor small,
narrative literature favors large — so you measure per collection, not globally. Letting data
pick the size beats guessing, especially since chunking is upstream of everything and expensive
to change later (it forces a re-embed).

---

### Q19. What happens to ingestion when a source schema changes upstream?

An upstream ERP/LIMS schema change (renamed column, new format) can silently break ingestion or,
worse, ingest *wrong* data that looks valid. Defenses: **schema validation at the boundary**
(reject or alert on unexpected shapes rather than ingesting garbage, Q13), **contract tests**
against source systems, and **lineage** so you can trace a bad record back to the change (Q12).
The dangerous failure is silent corruption — data that passes through and poisons retrieval — so
ingestion should fail loudly on schema surprises rather than best-effort guessing.

---

### Q20. How do you ingest data incrementally rather than reprocessing everything nightly?

Track **what changed** since the last run — via source timestamps, change-data-capture, or a
high-water mark — and process only new/modified records. For documents, re-ingest only those
whose version changed (Q11). Incremental ingestion keeps the store fresh without the cost of a
full rebuild, and it's gentler on source systems. The trade-off is complexity (tracking state,
handling deletes correctly) — which is why batch-full is the simple default and incremental is
adopted when volume or freshness demands it (Q8).

---

### Q21. How do you handle deletes — a document that must be *removed*, not just superseded?

Supersession (`07` Q11) keeps old versions for audit, but genuine deletes (a document ingested in
error, a right-to-be-forgotten request, `05` Q21) must remove data from *everywhere* it landed:
the source store, the ChromaDB vectors **and embeddings** (which themselves carry information,
`05` Q14), caches, and traces. A delete is harder than an insert precisely because the data
fanned out. The pipeline needs a delete path keyed on document/chunk ID that reaches all stores,
and a policy for backups — with the audit log as the deliberate exception where retention may be
legally required (`10` Q13).

---

### Q22. What is a dead-letter queue and why would ingestion need one?

When a record or document fails processing (corrupt file, schema mismatch, extraction error), you
don't want it to silently vanish *or* to crash the whole batch. A **dead-letter queue** captures
failed items with their error, so the good records proceed and the failures can be inspected and
reprocessed. For a regulated pipeline this matters: a document that *should* be in the knowledge
base but silently failed ingestion creates a **recall gap** — the system will abstain or miss
answers it should have, with no obvious signal. The DLQ turns silent ingestion failures into a
visible, actionable list.

---

### Q23. How do you ensure the structured DB and the vector store stay consistent?

They can drift — a document deleted from SQL but left in ChromaDB, or vice versa — producing
answers that cite records that no longer exist, or records with no retrievable text. Keep them
consistent with: a **shared document ID** linking the `documents` table row to its chunks (`07`
Q7), **transactional or idempotent** ingestion so partial failures don't leave half-written state
(Q17), and **reconciliation checks** that periodically verify every active document has chunks and
every chunk traces to an active document. Consistency between the two stores is what lets an answer
reliably join a retrieved clause to its exact source record (`07` Q14).

---

### Q24. What quality checks would you run *after* ingestion to validate it worked?

Don't assume ingestion succeeded — verify: **counts** (expected documents/chunks actually landed),
**spot-retrieval** (query for known content and confirm it returns), **embedding sanity** (no
zero/NaN vectors from a failed embed call), **metadata completeness** (every chunk has the fields
RBAC and citation need, Q10), and **dedup** (no accidental duplicates, Q13). These post-ingestion
checks catch the silent failures — a document that "ingested" but is unretrievable is worse than a
visible error, because it degrades answers invisibly (`06` Q21). Treat ingestion as
"done when verified," not "done when the job exits."

---

### Q25. How do you backfill or re-ingest a large corpus without taking the platform down?

Run the re-ingest **alongside** the live store rather than mutating it in place: build into a new
collection/index, verify it (Q24), then atomically switch retrieval to point at it (a
blue-green/aliasing pattern). This avoids serving from a half-rebuilt store — which would give
incomplete answers mid-run. It also gives a clean rollback: if the new index is worse, switch back
to the old one. Combined with idempotent, checkpointed processing (Q17), this makes even a full
re-embed (forced by a model or chunking change, `02` Q12) a safe, reversible operation rather than
an outage.

---

### Q26. How do you handle documents in multiple formats and languages in one pipeline?

A real corpus mixes PDFs, Word, scanned images, HTML, and multiple languages. The pipeline needs
**format-specific extractors** feeding a common downstream path (clean → chunk → embed → store,
`07` Q9): a PDF extractor, an OCR path for scans (`02` Q35), an HTML stripper, etc., each
producing normalized text. Language is handled by a **multilingual embedder** (`09` Q21) and
language metadata on each chunk. The design principle is a **pluggable extraction front-end** with
a uniform back-end — add a new format by adding an extractor, without touching chunking/embedding.
Normalization is where messy inputs become uniform, searchable chunks.

---

### Q27. What is chunk-level metadata vs document-level metadata, and why keep both?

**Document-level** metadata describes the whole source (title, product, version, effective date,
jurisdiction). **Chunk-level** adds per-chunk context (section/page, position in document, maybe a
generated summary, `02` Q27). Keep both because they serve different needs: document-level drives
RBAC and versioning (`05` Q5, `10` Q11) and dedup; chunk-level drives precise citation (`02` Q42)
and parent-document expansion (`02` Q29). A chunk inherits its document's metadata *and* carries
its own — so a retrieved chunk knows both "which SOP, which version" and "which clause, which
page." Losing either breaks a capability: no doc-level and RBAC fails; no chunk-level and citation
gets imprecise.

---

### Q28. How do you prevent sensitive data from being embedded where it shouldn't be?

Some fields (patient identifiers, raw PII) may need to be **excluded or masked before embedding**,
because once embedded they're in the vector store with inversion risk (`05` Q14) and harder to
remove (`07` Q21). The pipeline should apply **PII detection/redaction at ingestion** — mask or
tokenize sensitive spans before chunking — and tag classification metadata so RBAC can gate what
remains (`05` Q5). This is cheaper and safer than embedding everything and trying to filter at
retrieval. Deciding *what should never enter the store* is an ingestion-time governance decision,
not an afterthought at query time.

---

### Q29. How do you test that chunking didn't destroy meaning (e.g. split a critical clause)?

Chunking bugs are silent — a clause split across a boundary becomes unretrievable (`02` Q3) with
no error. Catch it by: **spot-checking** that known critical clauses survive as whole, retrievable
units; running **retrieval tests** for those clauses (query for them, confirm they return intact,
`07` Q24); and verifying **overlap** actually reconstructs boundary-spanning sentences. For
high-stakes documents, a review step that samples chunks for mid-sentence/mid-clause breaks is
worth it. The eval set's retrieval cases (`02` Q25) indirectly test this — if a known answer stops
being retrievable after a chunking change, chunking broke it.

---

### Q30. What's the ingestion story for *structured* enterprise data vs documents, side by side?

They diverge after extraction. **Documents** go extract → clean → chunk → embed → ChromaDB for
semantic retrieval. **Structured data** (batch records, deviations, inventory) goes through ETL
(PySpark/SSIS, `07` Q2–Q4) → validated, typed, deduplicated → relational store (SQL/Oracle) for
exact querying, *not* embedding (`07` Q14). The `documents` table links the two (`07` Q7) so an
answer can join a retrieved clause to an exact record (`12` Q26). Same governance (validation,
lineage, RBAC tagging) applies to both, but the *destination and retrieval mechanism* differ
because the question types differ — semantic for prose, exact for records.

---

### Q31. How do you handle a document that updates frequently vs. one that's essentially static?

Update frequency should drive ingestion strategy. A **static** document (an issued regulation,
a finalized SOP) is ingested once and rarely touched — batch is fine (`07` Q8). A **frequently-
changing** document (a living specification, a dashboard export) needs either scheduled re-ingest
or incremental/streaming updates (`07` Q20) so answers don't go stale. Tag documents with their
expected volatility so the pipeline knows how aggressively to refresh each. The failure to avoid:
treating a fast-changing source as static and serving months-old content, or wastefully re-
processing a static corpus nightly. Match refresh cadence to how fast the source actually moves.

---

### Q32. What's the right way to represent document hierarchy (sections, subsections) in the store?

Flat chunks lose the document's structure, but structure carries meaning — a clause's section tells
you what it governs. Preserve it as **chunk metadata**: section/subsection path, position, parent
document ID (`07` Q27). This enables parent-document retrieval (expand a chunk to its section, `02`
Q29), structure-aware citation ("SOP-114 §3.2," `02` Q42), and hierarchical handling of long
documents (`02` Q41). You don't need a separate graph for basic hierarchy — rich metadata on flat
chunks captures it — but if relationships *between* documents matter heavily, that's where GraphRAG
(`02` Q36) enters. Structure-as-metadata is the pragmatic default.

---

### Q33. How do you validate that a re-ingest didn't change answers it shouldn't have?

A re-ingest (new chunking, cleaned extraction, model change) can unintentionally shift retrieval
and thus answers. Validate by running the **eval set before and after** (`06` Q27) on the same
questions and comparing: answers to *unchanged* documents should stay stable; only content you
*meant* to change should move. Unexpected diffs flag a regression. The blue-green re-ingest pattern
(`07` Q25) makes this safe — verify the new index against the eval set *before* switching traffic.
This is the data-side equivalent of the CI quality gate: never swap the corpus blind, measure the
behavioral delta first.

---

### Q34. What metadata supports the compliance and audit requirements specifically?

Beyond retrieval needs (`07` Q10), compliance leans on specific fields: **version + effective/
retired dates** (reproduce what was active when an answer was given, `10` Q11), **source
provenance** (where the document came from, for lineage, `07` Q12), **classification** (drives
RBAC, `05` Q5), and a **document/record ID** linking to the structured store (`07` Q7). These let
the audit log reference *which version of which document* grounded an answer (`10` Q4) and let an
inspection reconstruct the state at a past date (`10` Q12). Metadata isn't just for finding
chunks — in a regulated platform it's load-bearing for the entire audit and reproducibility story.

---

### Q35. How would you ingest and keep current a very large, slowly-changing regulatory corpus?

Regulatory corpora (FDA/CDSCO guidance libraries) are big but change slowly and predictably. The
strategy: **bulk-ingest once** (distributed, `12` Q15), then **incremental updates** keyed on
official publication/revision events (`07` Q20) rather than polling everything. Retain superseded
versions (`07` Q11) since regulations' history matters for reproducibility (`10` Q23). Tag each
document with jurisdiction and effective date (`07` Q34) so retrieval can scope to the right region
and era. Because changes are infrequent and well-signposted (regulators announce revisions), an
event-driven incremental refresh is both efficient and keeps the corpus authoritative without
constant full rebuilds.

---

### Q36. How do you handle near-duplicate documents (e.g. the same SOP in two systems)?

The same content arriving from two sources (a document store and an email attachment, two ERP
instances) creates near-duplicates that waste `top_k` and skew retrieval by returning the "same"
answer twice (`07` Q13). Handling: **detect** near-duplicates at ingestion (content hashing for
exact, similarity for near), **canonicalize** to one authoritative copy with the others linked or
dropped, and track **provenance** so you know which source is canonical (`07` Q12). The governance
angle: when duplicates *disagree* (two versions of an SOP), that's not dedup — it's a conflict to
surface (`02` Q20) or resolve by version metadata (`10` Q11). Identical dupes get merged; divergent
ones get flagged.

---

### Q37. What's the difference between ingesting for retrieval vs. ingesting for analytics?

Same source data, different destinations and shapes. **For retrieval**, documents are chunked and
embedded for semantic search (`07` Q9); the goal is "find the relevant passage." **For analytics**,
structured data is modeled into tables/warehouses for aggregation and reporting (`07` Q30, `11`
Q11); the goal is "compute metrics over many rows." A deviation record might feed *both* — its text
embedded for Q&A, its structured fields loaded for a deviation-rate dashboard (`11` Q20). The
pipeline often forks: one branch optimizes for retrieval, one for analytical query, each with its
own schema and store, linked by shared IDs (`07` Q7).

---

### Q38. How do you ingest data that arrives in a stream (e.g. live deviation events)?

Streaming ingestion (`07` Q8) processes records as they arrive rather than in nightly batches —
needed when freshness is operationally critical (a new deviation should be queryable immediately).
The design: an event source (message queue/CDC) feeds a processor that validates, transforms, and
upserts each record idempotently (`07` Q17) into the right store, with a **dead-letter queue** for
failures (`07` Q22). For *documents*, streaming is rarer (SOPs don't change by the second); for
*structured events* it's where streaming earns its complexity. The trade-off is operational
overhead vs. latency-to-availability — adopt it only where stale-by-a-few-hours is genuinely a
problem, else batch is simpler and sufficient.

---

### Q39. How do you ensure ingested data respects the same access controls as everything else?

Access control starts at ingestion, not retrieval. Each document/record is tagged at ingestion with
**classification and scope metadata** (department, jurisdiction, sensitivity, `07` Q10, `05` Q5) so
RBAC can filter it later. Sensitive fields are redacted/tokenized *before* embedding where they
shouldn't be stored at all (`07` Q28). Ingestion itself is a **privileged action** — not every user
can add to the corpus (`05` Q17) — preventing both poisoning (`05` Q17) and the introduction of
untagged data that would bypass RBAC. The principle: data enters the store *already governed*, with
the metadata that downstream controls depend on. Un-tagged data is a security hole, so tagging is
part of ingestion's definition of done.

---

### Q40. What's the ingestion story for feedback and corrections that improve the system?

User feedback and expert corrections (`06` Q31) are themselves data that must be *ingested* into the
improvement loop — but carefully. They don't auto-update the corpus or model; instead they flow to
**expert review**, and confirmed corrections become **eval-set cases** (`06` Q27) and, where the
*source document* was wrong, trigger a **document correction/re-ingest** (`06` Q30, `07` Q11). So
the "ingestion" of feedback is really routing it into governed processes: review → eval set → (maybe)
data fix. The anti-pattern is treating raw feedback as ground truth and ingesting it directly, which
would let unverified user claims pollute the knowledge base — feedback opens an investigation, it
doesn't write to the corpus.

---

### Q41. How do you handle ingesting data that contains errors you can't fix at the source?

Sometimes the source document has a known error you can't correct upstream (an external regulation
with a typo, a legacy record). Options: ingest it **as-is with a flag/annotation** noting the known
issue (so retrieval surfaces it but reviewers are warned), **exclude** it if it's actively
misleading, or attach **corrective metadata** that the answer layer can surface alongside it. What
you must not do is silently "fix" an external authoritative document — that breaks fidelity to the
source and the audit story (`10` Q4). The principle: preserve what the source actually says, but make
known problems *visible* rather than hidden, so a reviewer isn't misled by faithfully-retrieved bad
content (`06` Q30).

---

### Q42. What's the role of a staging or quarantine area in ingestion?

New data shouldn't go straight into the live corpus — a **staging/quarantine** step lets you
validate, screen for injection (`05` Q17), check extraction quality (`07` Q24), dedup (`07` Q36),
and verify metadata completeness *before* it can affect answers. Only validated data is promoted to
the live store (echoing blue-green ingestion, `07` Q25). This matters because once bad data is
embedded and retrievable, it silently corrupts answers (`06` Q21) — catching problems in quarantine
is far cheaper than discovering them via a wrong answer in production. Quarantine is the ingestion
analogue of staging in CI/CD (`11` Q37): prove it's good before it goes live.

---

### Q43. How do you ingest and reconcile data from systems that disagree with each other?

Enterprise systems often hold overlapping data that conflicts (ERP vs. LIMS showing different values
for the same batch). Ingestion must decide: which is **authoritative** (a precedence rule by source
and field), whether to **surface the disagreement** rather than silently pick, and how to record
**lineage** so the conflict is traceable (`07` Q12). This is a data-governance decision, not a
technical one — someone must define the source-of-truth rules per data type. The failure to avoid is
ingesting both silently so retrieval returns contradictory facts with no signal (`02` Q20).
Reconciliation rules, defined with the business, are what turn conflicting sources into one coherent,
trustworthy record.

---

### Q44. What's the right granularity to track lineage — document, chunk, or field?

Lineage granularity should match what you need to **trace and reproduce** (`07` Q12). Document-level
("this came from the ERP export on date X") is the baseline. Chunk-level lets you trace which exact
passage grounded an answer (`07` Q27). Field-level (for structured data) traces individual values to
their source record and transformation. The regulated requirement — reproduce and defend any past
answer (`10` Q4) — usually demands at least **chunk-level for documents and record-level for
structured data**, with the transformation steps recorded. Finer granularity costs more to track but
buys more precise auditability; match it to the reproducibility standard you're held to, not to
"as much as possible."

---

### Q45. How do you handle very large individual files (a 1,000-page master document)?

A single huge document strains the pipeline differently from many small ones. Handling: **stream the
extraction** rather than loading it all into memory, **chunk hierarchically** preserving its section
structure (`02` Q41, `07` Q32), process in **batches** with checkpointing so a failure mid-document
can resume (`07` Q17), and ensure each chunk still carries document + section metadata so citations
stay precise despite the document's size (`02` Q57). The risk with giant files is memory blowups and
all-or-nothing failures — so the design processes them incrementally and resumably, treating the big
document as a stream of chunks rather than one object that must succeed or fail as a whole.

---

### Q46. How do you keep ingestion metadata consistent when it comes from multiple sources?

Different source systems describe the same concepts differently — one calls it "dept," another
"department," with different value sets. If ingested as-is, RBAC and filtering break because the
metadata doesn't line up (`05` Q5). The fix is **normalization/mapping at ingestion**: map each
source's fields and values onto a **canonical schema** (one agreed vocabulary for department,
jurisdiction, classification, `07` Q10) before storing. This is classic ETL normalization (`07` Q6)
applied to metadata. Inconsistent metadata is as damaging as inconsistent content — it silently
breaks the access control and scoping that depend on it — so canonicalizing it is part of ingestion's
governance job, not an afterthought.

---

### Q47. What's the right way to handle a document that belongs to multiple domains/collections?

A document relevant to several domains (an SOP touching both QA and manufacturing) shouldn't be
*copied* into multiple collections — copies drift and create dedup problems (`07` Q36, `03` Q49).
Better: store **one canonical copy** tagged with **multiple metadata values** (all applicable
departments/domains), so RBAC and routing can surface it to any authorized domain without
duplication. Physical duplication into separate collections is reserved for genuine **isolation**
needs (hard tenant separation, `12` Q14). The principle mirrors the retrieval side (`03` Q49): one
well-tagged copy beats many copies, because consistency and single-source-of-truth matter more than
the convenience of per-collection duplicates.

---

### Q48. How do you validate that structured data loaded correctly, beyond "the job didn't error"?

A job can succeed yet load *wrong* data (truncated fields, mis-mapped columns, silent type coercion).
Validation beyond exit code: **row counts** match the source, **referential integrity** holds (every
deviation links to a real batch, `07` Q7), **value sanity** (no nonsensical dates, negative
quantities, out-of-range values), **reconciliation** against source totals, and **spot-checks** of
sampled records against the source. This is the structured-data analogue of post-ingestion
verification for documents (`07` Q24). "The ETL ran" is not "the data is correct" — and wrong
structured data feeding an answer (a mis-loaded deviation value) is a correctness failure as serious
as a document problem (`06` Q14), so it gets the same verify-don't-assume discipline.

---

### Q49. How do you manage the lifecycle of data from ingestion to eventual archival or deletion?

Data has a full lifecycle the pipeline must govern: **ingest** (validate, tag, store), **active use**
(retrievable, current), **supersession** (a new version arrives, the old is retained but retired,
`07` Q11), **archival** (moved to cheaper long-term storage but still retrievable for audit, `10`
Q23), and eventual **deletion** (where legally permitted and required, `07` Q21, `05` Q21). Each
stage has rules — retention periods (`10` Q23), what stays retrievable, what's legally un-deletable
(audit records, `10` Q13). Managing the whole lifecycle, not just ingestion, is what keeps the corpus
both *current* (retired versions don't surface) and *compliant* (required history is retained) — a
document isn't "done" when ingested; it's managed until its governed end-of-life.

---

### Q50. What's the ingestion-side contribution to making answers reproducible?

Reproducibility (`10` Q4) depends heavily on ingestion doing its part: assigning stable **document
and chunk IDs** so an answer's cited chunks can be re-fetched (`07` Q44), recording **version and
effective dates** so you know which revision was active when (`07` Q34), **retaining superseded
versions** so past state is reconstructable (`07` Q11), and capturing **lineage** so each chunk
traces to its source (`07` Q12). Without this ingestion-side discipline, an audit couldn't reconstruct
what a past answer was grounded in — the retrieval and generation layers can only reproduce what the
*data layer* preserved. Reproducibility is designed in at ingestion as much as at query time; the
pipeline lays the foundation the audit story is built on.

---

### Q51. What's the single most common cause of bad answers that traces back to ingestion?

**Poor text extraction** — garbled PDFs, lost table structure, mangled layout (`07` Q9, Q16). It's
insidious because it's silent: extraction "succeeds," chunks get embedded, but they contain corrupted
or structure-less text, so retrieval matches poorly and answers are wrong or incomplete with no
obvious error (`06` Q21). Other ingestion-rooted causes — stale documents (`07` Q11), missing
coverage (`01` Q29), bad chunking (`07` Q29), wrong metadata (`07` Q46) — are real too, but dirty
extraction is the most frequently underestimated because teams assume "the document is in the system"
means "the document is usable." Verifying extraction quality (`07` Q24) catches the single highest-
yield ingestion problem.

---

### Q52. How do you decide what *not* to ingest?

Ingesting everything isn't free or wise. Exclude: **duplicates** (dedup, `07` Q36), **superseded
versions** from active retrieval (retain but retire, `07` Q11), **low-quality or untrustworthy
sources** that would pollute answers (`07` Q41), **data you have no right to use** or that violates
privacy if embedded (`07` Q28), and content outside the platform's scope. More documents means
broader coverage but also more noise, more to govern, and more attack surface (`05` Q17). The
discipline is **curation**: the corpus is a governed asset, not a dumping ground — what you *don't*
ingest protects answer quality as much as what you do. Deciding not to ingest something is a
legitimate, often overlooked, governance decision.

---

### Q53. How does ingestion support the platform's ability to answer "as of" a past date?

Point-in-time reproducibility (`10` Q35) requires ingestion to preserve **temporal state**: version
documents with effective/retired dates (`07` Q34), retain superseded versions rather than deleting
(`07` Q11), and timestamp when each was active. Then "what would the system have answered on date X?"
is answerable by reconstructing which document versions were active then. Without this ingestion-side
temporal discipline, the corpus only reflects *now*, and past answers become unreproducible (`10`
Q35) — a compliance failure (`10` Q50). Ingestion is where the platform's memory of its own past
state lives; designing it to retain history (not just current state) is what makes "as of" queries
and historical audits possible at all.

---

### Q54. What's the right way to handle ingestion of data with varying trust levels?

Not all sources are equally trustworthy — an official regulation vs. an internal draft vs. an
external document of uncertain provenance. Handle it with **provenance and trust metadata** (`07`
Q12): tag each document's source and trust level, let retrieval/ranking **prefer authoritative
sources**, and surface provenance in answers so a reviewer sees what grounded a claim. Low-trust or
unverified content might be excluded (`07` Q52), quarantined (`07` Q42), or flagged. The principle:
the platform shouldn't treat a shaky source and an authoritative one as equal evidence — trust level
is part of a source's metadata and should influence how (or whether) it's used, keeping answers
grounded in *authoritative* evidence, not just *any* retrieved text.

---

### Q55. How does ingestion quality set the ceiling for everything downstream?

Everything the platform answers is grounded in ingested content, so ingestion quality is the ceiling
(`01` Q53): clean, complete, well-chunked, correctly-tagged, current data *enables* good answers but
doesn't guarantee them; dirty, incomplete, stale, or mis-tagged data *caps* answer quality no matter
how good retrieval and generation are (`06` Q30). Garbage in, grounded garbage out. This is why
ingestion gets the same rigor as the AI — validation, dedup, extraction QA, metadata governance,
versioning (`07` Q13, Q24, Q46) — and why "we added the documents" is the *start* of ensuring answer
quality, not the end. The unglamorous data layer is where answer quality is actually won or lost
(`01` Q53, `12` Q29).
