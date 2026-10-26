# Long-Document Summarizer with Retrieval

> **Category:** RAG & Knowledge Systems · **Project #03** · slug `long-doc-summarizer`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Summarize and answer questions over **very long documents** (books, 10-K filings, contracts) that exceed the model context window, using retrieval + hierarchical (map-reduce/refine) summarization and **parent-document (small-to-big) retrieval**.
**Problem:** context windows are finite and LLMs under-use middle-of-context information (Liu et al., 2023); naive truncation loses content. **Objectives:** faithful summaries, full-document coverage, bounded cost, grounded QA with citations.
**Use cases:** financial filing digests, contract review, research-paper/book summaries, compliance.

## 2. Requirements
**Functional:** ingest long docs; hierarchical chunking; parent-document retrieval; map-reduce + refine summarization; section/global summaries; grounded QA with citations. **Non-functional:** handle 100k–1M+ token docs; bounded token budget/cost; faithfulness ≥ 0.9; coverage metric reported.

## 3. Architecture
```mermaid
flowchart TB
    DOC[Long document] --> HC[Hierarchical chunker]
    HC --> SC[Small child chunks]
    HC --> PC[Large parent chunks]
    SC --> E[Embed children]
    E --> VDB[(Vector store)]
    PC --> STORE[(Parent store)]
    subgraph Summarize
        MAP[Map: summarize each parent] --> RED[Reduce: combine] --> GSUM[Global summary]
        MAP --> REF[Refine pass optional]
    end
    subgraph QA
        Q[Question] --> RET[Retrieve children → fetch parents]
        RET --> VDB
        RET --> STORE
        RET --> GEN[Generate grounded answer]
    end
    GEN --> OG[Guardrails: faithfulness/coverage]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Hierarchical chunker | parent (large) + child (small) chunks; preserve section tree |
| Child embedder | embed small chunks for precise retrieval |
| Parent store | hold large chunks returned for context (small-to-big) |
| Map summarizer | summarize each section/parent |
| Reduce/refine | combine section summaries into global; refine sequentially |
| Retriever | retrieve children, expand to parents, MMR for coverage |
| QA generator | grounded answer + citations |
| Guardrails | faithfulness vs source, coverage, numeric checks |

## 5. Tech Stack
LangChain/LlamaIndex (ParentDocumentRetriever, map-reduce/refine chains) · vector store · long-context LLM · eval: faithfulness + coverage.

## 6. Data & Schema
```mermaid
erDiagram
    DOCUMENT ||--o{ PARENT : has
    PARENT ||--o{ CHILD : has
    CHILD ||--|| EMBEDDING : has
    DOCUMENT { uuid id PK; string title; int total_tokens }
    PARENT { uuid id PK; uuid document_id FK; text content; string section; int order }
    CHILD { uuid id PK; uuid parent_id FK; text content; int order }
    EMBEDDING { uuid child_id PK; vector v; string model }
    SUMMARY { uuid id PK; uuid document_id FK; string level; text content }
```

## 7. API
`POST /summarize {document_id, mode: "mapreduce"|"refine", length}` → `{summary, sections[], coverage}`
`POST /ask {document_id, question}` → `{answer, citations[], refused}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- **Small-to-big (parent-document):** index **small child chunks** (precise match) but return their **large parent chunks** (rich context). Best of both: retrieval precision + generation context.
- Hierarchical chunking preserves the section tree; parents ≈ 2–4k tokens, children ≈ 256–512 tokens.
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Parent-document retrieval | retrieve child, serve parent |
| MMR | diversify sections for coverage (avoid summarizing one section 5×) |
| Hierarchical / map-reduce retrieval | retrieve per-section then combine |
| Re-rank + ordering | place strongest context at prompt edges to counter "lost in the middle" (Liu et al., 2023) |
### 8.3 Shape of a retrieved record
```jsonc
{ "child_id":"ch_9", "parent_id":"p_3", "section":"Risk Factors",
  "score_dense":0.82, "returned_content":"<full parent chunk>", "order":12 }
```
### 8.4 MMR (coverage) formula
```
MMR = argmax_{d}  [ λ·sim(d,q) − (1−λ)·max_{d'∈S} sim(d,d') ]   # λ≈0.5 balances relevance vs diversity
```
### 8.5 Ablation
child/parent sizes; MMR λ; map-reduce vs refine; context ordering (edges vs naive) measured against faithfulness + coverage.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    S[Summary/answer] --> G1[Faithfulness vs source NLI/judge]
    G1 --> G2[Coverage check - sections represented?]
    G2 --> G3[Numeric/entity consistency vs source]
    G3 --> G4[PII redaction]
    G4 --> G5[Refuse/regenerate gate]
```
| Guardrail | Mechanism | On violation |
|-----------|-----------|--------------|
| Faithfulness | each summary claim entailed by source chunk (NLI/judge) | regenerate/flag |
| Coverage | measure fraction of sections reflected; flag omissions | re-summarize missing |
| Numeric/entity consistency | numbers/dates/names in summary must match source | flag/correct |
| PII redaction | mask sensitive data | redact |
| Input | injection scan on document content (indirect injection) | sanitize |

**Failure handling:** coverage gap → targeted re-summarize of missing sections; unfaithful claim → regenerate with stricter grounding; else emit partial + flag.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant R as Retriever
    participant LLM
    participant G as Guardrails
    U->>API: /summarize(document_id, mapreduce)
    API->>LLM: map each parent → section summaries
    API->>LLM: reduce → global summary
    API->>G: faithfulness + coverage
    G-->>API: ok / re-summarize gaps
    API-->>U: summary + sections + coverage
```

## 10b. Backend Design
Async summarization jobs (long-running) on a queue; QA path synchronous. Services: Ingest/Chunk worker, Summarize worker, QA Service. Checkpoint partial summaries for resumability. Token-budget governor caps cost.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Document viewer + outline | navigate sections, see per-section summaries |
| Global summary pane | with coverage meter + section links |
| QA box | grounded answers with citations jumping to source span |
| Job status | progress for long summarization jobs |

Frontend↔backend: `/summarize` is async (poll job); `/ask` sync. State: Idle→Summarizing→Ready; QA Idle→Loading→Answered/Refused.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `MAX_CONTEXT_TOKENS`, `PARENT_SIZE`, `CHILD_SIZE`, `MMR_LAMBDA`, `SUMMARY_MODE`. Summarize workers scale by job queue; store parents + summaries.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | 500k-token doc | completes within token budget; global summary produced |
| T2 | fact in middle section | retrieved & cited (parent-doc + ordering beats naive) |
| T3 | summary claim not in source | faithfulness guardrail flags/regenerates |
| T4 | omitted section | coverage check catches; re-summarize |
| T5 | numeric figure in filing | matches source; numeric guard passes |
| T6 | map-reduce vs refine | compare faithfulness/coverage/cost |

## 14. Results, Limitations, Improvements
**Results:** parent-doc + ordering + coverage checks beat naive truncation on faithfulness/coverage. **Limitations:** cost on very long docs; refine is sequential/slow; cross-section reasoning limited. **Improvements:** long-context models (Beltagy et al., 2020 line of work), graph summary (#05), corrective retrieval (#29).

## 15. Conclusion & References
Retrieval-augmented hierarchical summarization with enforced faithfulness and coverage. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: retrieval from #02; ordering insight from Liu et al. 2023; see #05, #09, #29.
