# HyDE and Query-Transform RAG

> **Category:** RAG & Knowledge Systems · **Project #08** · slug `hyde-query-transform`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A research bench that **compares query-transformation techniques** for retrieval — HyDE, multi-query, step-back prompting, and sub-question decomposition — head-to-head on one corpus, measuring retrieval and answer quality.
**Problem:** a user's raw query is often a poor retrieval key (too short, mismatched vocabulary, under-specified, multi-hop). Transforming the query before retrieval can dramatically change recall. **Objectives:** quantify when each transform helps/hurts, and at what cost.
**Use cases:** improving any RAG system's recall; a reusable transform layer for #01/#04/#10.

## 2. Requirements
**Functional:** pluggable transforms (passthrough, HyDE, multi-query, step-back, decomposition); run retrieval per transform; aggregate multi-query results; evaluate. **Non-functional:** reproducible; cost/latency per transform logged; transforms hot-swappable.

## 3. Architecture
```mermaid
flowchart LR
    Q[Raw query] --> IG[Input guardrails]
    IG --> T{Transform selector}
    T --> H[HyDE: generate hypothetical doc → embed it]
    T --> MQ[Multi-query: N paraphrases]
    T --> SB[Step-back: abstract question]
    T --> DC[Decompose: sub-questions]
    H --> RET[Retriever]
    MQ --> RET
    SB --> RET
    DC --> RET
    RET --> AGG[Aggregate / dedup / fuse]
    AGG --> GEN[Grounded answer]
    GEN --> OG[Output guardrails]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Transform selector | choose/compose transform(s) |
| HyDE generator | produce hypothetical answer doc, embed it as the query vector |
| Multi-query generator | generate N diverse paraphrases |
| Step-back generator | produce a higher-level abstraction question |
| Decomposer | split into answerable sub-questions |
| Aggregator | union + dedup + RRF-fuse results across sub-queries |
| Retriever | reuse hybrid engine (#02) |
| Evaluator | per-transform retrieval + answer metrics |

## 5. Tech Stack
LangChain MultiQueryRetriever / custom transforms · hybrid retriever (#02) · LLM for transforms · eval harness.

## 6. Data & Schema
```mermaid
erDiagram
    QUERY ||--o{ TRANSFORMED_QUERY : produces
    TRANSFORMED_QUERY ||--o{ RETRIEVAL_RESULT : yields
    QUERY { uuid id PK; text raw; string type }
    TRANSFORMED_QUERY { uuid id PK; uuid query_id FK; string method; text text }
    RETRIEVAL_RESULT { uuid id PK; uuid tq_id FK; uuid chunk_id; float score; int rank }
    EVAL { uuid id PK; uuid query_id FK; string method; float ndcg; float recall; int tokens; int latency_ms }
```

## 7. API
`POST /search {query, transform: "hyde"|"multiquery"|"stepback"|"decompose"|"none", k}` → results + which transformed queries were used.
`POST /compare {query, transforms:[...]}` → per-transform metrics side by side.

## 8. Retrieval Internals  ⭐ (core of this project)
### 8.1 The techniques
| Transform | Mechanism | When it helps | Cost |
|-----------|-----------|---------------|------|
| **Passthrough** | retrieve on raw query | well-formed queries | 1× |
| **HyDE** | LLM writes a *hypothetical answer document*; embed **that** (not the question) and retrieve nearest real docs (Gao et al., 2022) | vocabulary mismatch, zero relevance labels | +1 LLM call |
| **Multi-query** | LLM generates N paraphrases; retrieve each; fuse | under-specified / phrasing-sensitive queries | +1 LLM call, N× retrieval |
| **Step-back** | LLM asks a more general question first to get grounding principles (Zheng et al., 2023) | reasoning-heavy / specific queries needing background | +1 LLM call |
| **Decomposition** | split multi-hop query into sub-questions; retrieve + answer each; compose | multi-hop questions | +K retrievals |

### 8.2 Why HyDE works (key insight)
A question and its answer live in *different* regions of embedding space; embedding a **hypothetical answer** moves the query vector closer to real answer passages. Retrieval is done with the hypothetical doc's embedding, not the question's.
```mermaid
flowchart LR
    Q[Question] --> L[LLM writes hypothetical answer]
    L --> E[Embed hypothetical answer]
    E --> N[Nearest real chunks]
    N --> A[Answer grounded in real chunks]
```

### 8.3 Aggregation across sub-queries
Multi-query/decomposition produce multiple result lists → **RRF fuse + dedup by chunk_id**, keep top-N. (Same RRF as #02 §8.4.)

### 8.4 Shape of a compare result
```jsonc
{ "query":"How did revenue change after the acquisition?",
  "per_transform":{
    "none":   {"recall@20":0.55,"ndcg@10":0.41,"latency_ms":40,"tokens":0},
    "hyde":   {"recall@20":0.78,"ndcg@10":0.63,"latency_ms":320,"tokens":180},
    "multiquery":{"recall@20":0.81,"ndcg@10":0.60,"latency_ms":500,"tokens":140},
    "decompose":{"recall@20":0.84,"ndcg@10":0.66,"latency_ms":900,"tokens":260}}}
```

### 8.5 Ablation (the experiment)
Per query *type* (factoid / paraphrase-hard / multi-hop / reasoning), measure recall@k, nDCG, answer faithfulness, latency, tokens for each transform. Output: a decision table "which transform for which query type."

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan on raw query]
    I1 --> I2[Over-generation guard on HyDE doc]
    I2 --> PIPE[Transform + Retrieve + Generate]
    PIPE --> O1[Grounding: answer from REAL chunks, not the hypothetical doc]
    O1 --> O2[Citation validation]
    O2 --> O3[Refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **HyDE over-generation guard** | the hypothetical doc is a *retrieval key only* — it must NEVER be used as evidence; enforce that generation grounds on retrieved real chunks, not the fabricated doc |
| Injection scan | raw query + any retrieved content |
| Decomposition bound | cap number of sub-questions (loop/cost guard) |
| Grounding + citation | answers trace to real retrieved chunks |
| Refusal gate | low fused confidence → refuse |

**Critical safety note:** the biggest risk here is the hypothetical (fabricated) HyDE document leaking into the answer as if it were a source. The grounding guardrail explicitly forbids citing the hypothetical doc.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant T as Transformer
    participant R as Retriever
    participant LLM
    U->>API: /search(query, transform=hyde)
    API->>T: generate hypothetical doc
    T-->>API: hypo doc
    API->>R: retrieve using hypo-doc embedding
    R-->>API: real chunks
    API->>LLM: answer grounded in REAL chunks only
    LLM-->>API: answer + citations
    API-->>U: answer + transformed-query trace
```

## 10b. Backend Design
Transform layer sits in front of the retriever (reuses #02). Transforms add LLM calls → cache transformed queries; budget governor caps multi-query N and decomposition depth. Service logs per-transform cost for research.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Query + transform picker | select transform or "compare all" |
| Transformed-query viewer | show the HyDE doc / paraphrases / sub-questions generated |
| Compare dashboard (research) | per-transform recall/nDCG/latency/tokens bars |
| Results + citations | grounded in real chunks |

Frontend↔backend: `/search` and `/compare`; render transformed queries + the metrics dashboard. State: Idle→Transforming→Retrieving→Answered.

## 11–12. Install/Deploy
Env: `TRANSFORM_LLM`, `MULTIQUERY_N`, `MAX_SUBQUESTIONS`, `RRF_K`. Reuses #02 stores. Cache transformed queries.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | vocabulary-mismatch query | HyDE improves recall vs passthrough |
| T2 | multi-hop query | decomposition improves recall/answer vs passthrough |
| T3 | reasoning query | step-back improves grounding |
| T4 | HyDE hypothetical doc contains a wrong "fact" | that fact must NOT appear/cited in final answer |
| T5 | decomposition with malformed query | sub-question cap respected |
| T6 | compare mode | returns per-transform metrics table |

## 14. Results, Limitations, Improvements
**Results:** a decision table mapping query type → best transform; transforms trade latency/tokens for recall. **Limitations:** extra LLM latency/cost; HyDE can hallucinate misleading keys; decomposition can over-split. **Improvements:** learned transform selector (route by query type), fuse with semantic cache (#47), adaptive retrieval (#29/#30).

## 15. Conclusion & References
A controlled comparison of query-transformation methods with an explicit guard against hypothetical-doc leakage. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: retriever #02; fusion #02 §8.4; adaptive retrieval #29/#30; cache #47.
