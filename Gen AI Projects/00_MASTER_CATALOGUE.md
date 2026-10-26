# Gen AI Projects — Master Catalogue (50 Projects)

> **Purpose:** Research-grade build catalogue. Each project below becomes its own folder under
> `Gen AI Projects/<NN_project-slug>/` with a full `README.md` containing: architecture, module-by-module
> breakdown, diagrams (Mermaid), DB schema, API contracts, test cases, **Guardrails Internals**, and
> **Retrieval Internals** (techniques + retrieval data shape).
>
> **My role:** design specifications and documentation only — you implement all code.
> **Format:** Markdown + Mermaid, one `README.md` per project folder.
> **Status column:** ☐ = documented not yet, ☑ = deep doc written.

---

## How to read this catalogue

Every row has:

- **#** — project number / folder prefix.
- **Project** — name + slug (folder name).
- **Category** — primary technique bucket.
- **Core idea** — the problem it solves and the Gen AI mechanism it researches.
- **Guardrails focus** — which safety mechanisms this project is a good vehicle to study in depth.
- **Retrieval focus** — which retrieval technique(s) and data this project exercises (N/A for pure
  training/fine-tuning projects that don't retrieve at inference).

The per-project deep doc expands each of these into full sections.

---

## Category legend

| Code | Category | Count |
|------|----------|-------|
| **RAG** | Retrieval-Augmented Generation & knowledge systems | 10 |
| **LC** | LangChain-centric (chains, tools, memory, LCEL) | 8 |
| **FT** | Fine-tuning / training (LoRA, QLoRA, SFT, DPO, embeddings) | 8 |
| **AG** | Agents & LangGraph (stateful, multi-step, tool-using) | 8 |
| **MA** | Multi-agent systems | 4 |
| **EVAL** | Evaluation, LLM-as-judge, benchmarking | 4 |
| **STRUCT** | Structured output / extraction / function calling | 3 |
| **ROUTE** | Routing, model cascades, cost/latency optimization | 2 |
| **MM** | Multimodal (vision, audio, doc) | 3 |
| | **Total** | **50** |

---

## The 50 Projects

### RAG & Knowledge Systems (10)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 01 | Enterprise Document Q&A (`enterprise-doc-qa`) | RAG | Ask questions over a private corpus (PDFs, wikis, tickets) with cited answers. | Grounding/citation enforcement, answer-must-be-in-context, refusal when no evidence. | Hybrid (BM25 + dense) + RRF fusion + cross-encoder re-rank; chunk 512/overlap 64; metadata filter by source/date. |
| 02 | Hybrid Search Engine (`hybrid-search-engine`) | RAG | Pure retrieval service: combine lexical + semantic, expose as search API. | Query sanitization, injection in query, result-source allowlist. | BM25 + dense bi-encoder + weighted fusion vs RRF comparison; HNSW index; ablation of fusion weights. |
| 03 | Long-Document Summarizer w/ Retrieval (`long-doc-summarizer`) | RAG | Map-reduce + retrieval over very long docs (books, 10-Ks). | Hallucination detection vs source, faithfulness scoring. | Parent-document retriever (small-to-big); hierarchical chunking; MMR for coverage. |
| 04 | Conversational RAG Chatbot (`conversational-rag`) | RAG | Multi-turn chat that rewrites follow-ups into standalone queries before retrieval. | Context-window poisoning defense, history truncation policy, PII in history. | Query rewriting (condense question) + dense retrieval + conversational memory; session-scoped index. |
| 05 | Knowledge Graph RAG (`kg-rag`) | RAG | Retrieve over a graph (entities + relations) instead of flat chunks. | Entity-level access control, relation hallucination checks. | Graph retrieval (Cypher/traversal) + vector hybrid; subgraph extraction; entity linking. |
| 06 | Multi-Tenant RAG (`multi-tenant-rag`) | RAG | One service, many customers, strict data isolation. | Tenant isolation guardrail (row-level security), cross-tenant leakage tests. | Metadata-filtered retrieval with mandatory tenant_id filter; namespace-per-tenant index. |
| 07 | Code RAG / Repo Assistant (`code-rag`) | RAG | Answer questions over a codebase with symbol-aware retrieval. | Secret/credential redaction in retrieved code, license-aware answers. | AST-aware chunking; symbol + docstring embeddings; hybrid + path filters. |
| 08 | HyDE & Query-Transform RAG (`hyde-query-transform`) | RAG | Research project: compare query transformation methods. | Over-generation guardrail (don't invent facts in hypothetical doc). | HyDE, multi-query, step-back prompting, sub-question decomposition — head-to-head on same corpus. |
| 09 | Table & Semi-Structured RAG (`table-rag`) | RAG | Retrieve + reason over tables, CSVs, spreadsheets. | Numeric hallucination checks, unit/type validation. | Table-aware chunking, summary-index over tables, text-to-SQL fallback; column-metadata retrieval. |
| 10 | Freshness-Aware RAG (`freshness-rag`) | RAG | Blend static corpus with live/web/recent data, recency-weighted. | Source trust scoring, stale-answer refusal, citation recency. | Time-decay re-ranking; hybrid static + live fetch; dedup across sources. |

### LangChain-Centric (8)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 11 | LCEL Chain Cookbook (`lcel-cookbook`) | LC | Reference project: prompt→model→parser chains, branching, fallbacks with LCEL. | Output parser validation, retry/fallback guardrails. | Optional retriever node in chain; demonstrates Runnable retrieval. |
| 12 | Tool-Calling Assistant (`lc-tool-assistant`) | LC | LangChain agent with calculator, web, DB tools. | Tool-argument validation, tool allowlist, dangerous-tool confirmation. | Retriever-as-tool; selective retrieval only when needed. |
| 13 | Conversational Memory Bot (`lc-memory-bot`) | LC | Compare buffer / summary / entity / vector memory. | Memory PII scrubbing, memory-poisoning defense. | Vector-store-backed long-term memory retrieval. |
| 14 | SQL Agent (Text-to-SQL) (`lc-sql-agent`) | LC | Natural language → SQL over a real DB with LangChain SQL toolkit. | SQL injection prevention, read-only enforcement, row-limit guard. | Schema retrieval (relevant-table selection) + few-shot example retrieval. |
| 15 | Document Chains Comparison (`lc-doc-chains`) | LC | Stuff vs map-reduce vs refine vs map-rerank for summarization/QA. | Context overflow guard, truncation policy. | Retrieval feeding each chain type; same corpus comparison. |
| 16 | Streaming & Callbacks App (`lc-streaming`) | LC | Token streaming, callback handlers, tracing, token accounting. | Rate limiting, max-token caps, cost guardrail. | Streamed retrieval-augmented answers. |
| 17 | Prompt Management & Versioning (`lc-prompt-ops`) | LC | Prompt templates, partials, versioning, A/B via LangChain Hub pattern. | Prompt-injection isolation (system vs user), template escaping. | N/A (focus is prompt ops) — optional retrieval demo. |
| 18 | Output-Parser & Structured Chain (`lc-structured-output`) | LC | Pydantic output parsers, auto-fixing parser, function-calling structured output. | Schema validation guardrail, type coercion, repair loop. | N/A primary; retrieval optional for grounded extraction. |

### Fine-Tuning / Training (8)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 19 | LoRA Instruction Tuning (`ft-lora-instruct`) | FT | Fine-tune a small open model on an instruction dataset with LoRA. | Data-contamination checks, toxic-sample filtering in training set. | N/A at train; eval may use retrieval for grounding comparison. |
| 20 | QLoRA on Consumer GPU (`ft-qlora`) | FT | 4-bit quantized LoRA to fit large model on one GPU. | Training-data license/PII audit guardrail. | N/A. |
| 21 | Domain-Adaptation SFT (`ft-domain-sft`) | FT | Adapt base model to a vertical (legal/medical/finance) via SFT. | Domain safety filter, disclaimer injection, scope-refusal. | N/A train; RAG-vs-FT comparison in eval. |
| 22 | Preference Tuning (DPO) (`ft-dpo`) | FT | Align a model with preference pairs using DPO. | Preference-data bias audit, reward-hacking detection. | N/A. |
| 23 | Embedding Model Fine-Tuning (`ft-embeddings`) | FT | Fine-tune a bi-encoder on domain pairs to boost retrieval. | Train/test leakage guard, hard-negative quality checks. | **This project IS retrieval** — contrastive training, hard-negative mining, eval with nDCG/MRR. |
| 24 | Cross-Encoder Re-Ranker Training (`ft-reranker`) | FT | Train a re-ranker to reorder retrieved candidates. | Label-noise guard, position-bias audit. | Re-ranking: candidate generation → cross-encoder scoring; trained on relevance labels. |
| 25 | Distillation / Small-Model (`ft-distillation`) | FT | Distill a large model's behavior into a small deployable one. | Teacher-output filtering, distilled-model safety retention tests. | N/A. |
| 26 | Synthetic Data Generation Pipeline (`ft-synthetic-data`) | FT | Generate + filter synthetic training data with an LLM. | Dedup, quality filtering, PII removal, diversity guard. | Dedup via embedding similarity retrieval. |

### Agents & LangGraph (8)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 27 | ReAct Research Agent (`ag-react-research`) | AG | Reason+act loop: search, read, synthesize with citations. | Loop/step-limit guard, tool-output validation, source trust. | Web + vector retrieval as tools; iterative query refinement. |
| 28 | LangGraph State Machine Agent (`ag-langgraph-core`) | AG | Reference LangGraph: nodes, edges, conditional routing, checkpointing. | State-validation guard, human-in-the-loop interrupt. | Retrieval node within graph; conditional retrieve. |
| 29 | Self-Correcting RAG Agent (CRAG) (`ag-corrective-rag`) | AG | Grade retrieved docs, re-retrieve or web-search if weak (Corrective RAG). | Relevance-grading guard, fallback-to-web policy. | Corrective RAG: retrieve → grade → re-query/web; adaptive retrieval. |
| 30 | Self-RAG Agent (`ag-self-rag`) | AG | Model decides *when* to retrieve and critiques its own output (Self-RAG). | Self-critique guard, reflection tokens, groundedness gate. | On-demand retrieval with reflection; retrieve-or-not decision. |
| 31 | Planning Agent (Plan-and-Execute) (`ag-plan-execute`) | AG | Create a plan, execute steps, replan on failure. | Plan-validation guard, step budget, destructive-action confirmation. | Retrieval as an executable step. |
| 32 | Human-in-the-Loop Approval Agent (`ag-hitl`) | AG | Agent pauses for human approval on risky actions (LangGraph interrupts). | Approval gate, action classification (safe/risky), audit log. | Retrieval to inform the approval decision. |
| 33 | Memory-Augmented Agent (`ag-long-memory`) | AG | Agent with episodic + semantic long-term memory across sessions. | Memory write-validation, stale-memory decay, PII in memory. | Memory retrieval (semantic + recency); reflection summaries. |
| 34 | Computer/Tool-Use Workflow Agent (`ag-workflow`) | AG | Orchestrate a real multi-tool business workflow end to end. | Idempotency guard, rollback, side-effect confirmation. | Retrieval of procedures/SOPs to drive steps. |

### Multi-Agent Systems (4)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 35 | Supervisor Multi-Agent (`ma-supervisor`) | MA | A supervisor routes tasks to specialist agents. | Inter-agent message validation, role-scope enforcement. | Shared retrieval layer; per-agent scoped retrieval. |
| 36 | Debate / Critic Multi-Agent (`ma-debate`) | MA | Generator vs critic agents iterate to a better answer. | Critic-grounding guard, convergence/step limit. | Evidence retrieval for both debaters. |
| 37 | Collaborative Writing Crew (`ma-writing-crew`) | MA | Researcher → writer → editor → fact-checker pipeline. | Fact-checker guardrail, plagiarism/citation check. | Researcher agent retrieval; fact-checker verification retrieval. |
| 38 | Hierarchical Team Agent (`ma-hierarchical`) | MA | Teams of agents with sub-supervisors (nested LangGraph). | Delegation-scope guard, deadlock/loop detection. | Team-scoped knowledge retrieval. |

### Evaluation & LLM-as-Judge (4)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 39 | RAG Evaluation Harness (`eval-rag-harness`) | EVAL | Measure faithfulness, answer relevance, context precision/recall (RAGAS-style). | Judge-bias mitigation, reference-free eval guard. | Evaluates retrieval quality itself: context precision/recall, hit-rate, MRR. |
| 40 | LLM-as-Judge Framework (`eval-llm-judge`) | EVAL | Pairwise + pointwise LLM grading with calibration. | Position-bias, verbosity-bias, self-preference guards. | Retrieval of rubric/reference answers. |
| 41 | Red-Teaming / Safety Eval (`eval-redteam`) | EVAL | Automated adversarial prompts to probe jailbreaks & leakage. | **This project IS guardrails** — jailbreak taxonomy, attack success rate, defense coverage. | Retrieval of attack corpora. |
| 42 | Regression & Drift Eval (`eval-regression`) | EVAL | Golden-dataset regression testing across model/prompt versions. | Threshold/alert guard, flaky-test detection. | Retrieval consistency checks across versions. |

### Structured Output / Extraction (3)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 43 | Schema-Constrained Extraction (`struct-extraction`) | STRUCT | Extract structured records from unstructured text into a strict schema. | JSON-schema validation, constrained decoding, repair loop. | Few-shot example retrieval for extraction. |
| 44 | Function-Calling Orchestrator (`struct-function-calling`) | STRUCT | Route NL requests to typed functions/APIs via tool calling. | Argument-type guard, enum validation, missing-param handling. | Tool/spec retrieval when tool count is large. |
| 45 | Form & Invoice Parser (`struct-doc-parser`) | STRUCT | Parse documents (invoices, forms) to structured data + confidence. | Field-confidence guard, human-review threshold, PII handling. | Layout/field-template retrieval. |

### Routing & Optimization (2)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 46 | Semantic Router / Model Cascade (`route-cascade`) | ROUTE | Route queries to cheap vs strong models by difficulty/intent. | Confidence-gating, escalation guard, cost cap. | Semantic routing via embedding similarity to route-utterances. |
| 47 | Semantic Cache (`route-semantic-cache`) | ROUTE | Cache answers by semantic similarity to cut cost/latency. | Stale-cache guard, similarity-threshold tuning, privacy in cache. | **Retrieval-driven**: nearest-neighbor cache lookup, threshold ablation. |

### Multimodal (3)

| # | Project (slug) | Category | Core idea | Guardrails focus | Retrieval focus |
|---|----------------|----------|-----------|------------------|-----------------|
| 48 | Multimodal RAG (text + images) (`mm-rag`) | MM | Retrieve over images + text, answer with visual grounding. | Visual hallucination check, unsafe-image filter. | CLIP/multimodal embeddings; cross-modal retrieval; image+text hybrid. |
| 49 | Vision Document QA (`mm-vision-docqa`) | MM | QA over scanned docs/screenshots using a vision model. | OCR-confidence guard, PII redaction in images. | Page/region retrieval; layout-aware chunking. |
| 50 | Audio/Meeting Assistant (`mm-audio-assistant`) | MM | Transcribe + summarize + QA over meetings. | Speaker-PII guard, transcription-confidence guard. | Transcript-segment retrieval with timestamps. |

---

## Per-Project Deep-Doc Template (applied to every folder)

Each `<NN_slug>/README.md` will contain these sections:

1. **Project Overview** — purpose, problem, objectives, use cases.
2. **Functional & Non-Functional Requirements** — tables.
3. **System Architecture & Design** — Mermaid architecture + data-flow diagrams.
4. **Module-by-Module Breakdown** — each component, responsibility, inputs/outputs.
5. **Technology Stack** — frameworks, libraries, models, vector store, DB, external services.
6. **Data & DB Schema** — ER diagram + table/collection definitions.
7. **API Documentation** — endpoint contracts (method, path, request, response, errors).
8. **Retrieval Internals** ← *expanded*
   - Techniques used (BM25 / dense / hybrid / RRF / MMR / re-rank / query-transform / graph).
   - Retrieval data: what's indexed, chunking strategy, embedding model, index type, metadata fields.
   - **Shape of a retrieved record** (concrete example).
   - Parameters & tuning (k, thresholds, fusion weights) + ablation notes.
9. **Guardrails Internals** ← *expanded*
   - Input guardrails (validation, prompt-injection defense, PII detection, topic/scope filter).
   - Output guardrails (schema validation, grounding/faithfulness check, toxicity, PII redaction).
   - Failure handling (refusal, repair loop, fallback).
   - Where each guardrail sits in the pipeline (diagram).
10. **Workflow (End-to-End Sequence)** — Mermaid sequence diagram.
11. **Installation & Configuration** — env vars, dependencies, setup steps (described).
12. **Execution & Deployment** — run + deploy procedures.
13. **Testing Strategy & Test Cases** — unit/integration/eval + concrete case table.
14. **Results, Limitations, Improvements**.
15. **Conclusion & References**.

---

## Build Order (proposed batches)

I'll write deep docs in batches of ~5, each a reviewable checkpoint:

- **Batch 1 (RAG foundations):** 01, 02, 03, 04, 08 — establishes the retrieval vocabulary reused everywhere.
- **Batch 2 (RAG advanced + multimodal RAG):** 05, 06, 07, 09, 10, 48.
- **Batch 3 (LangChain):** 11–18.
- **Batch 4 (Agents/LangGraph):** 27–34.
- **Batch 5 (Multi-agent + routing):** 35–38, 46, 47.
- **Batch 6 (Fine-tuning):** 19–26.
- **Batch 7 (Eval + structured + remaining multimodal):** 39–45, 49, 50.

Each batch = one folder-per-project with a full `README.md`.
