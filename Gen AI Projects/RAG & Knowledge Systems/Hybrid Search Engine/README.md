# Hybrid Search Engine

> **Category:** RAG & Knowledge Systems · **Project #02** · slug `hybrid-search-engine`
> Full technical design specification. You implement; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
A standalone **search service** (not a full QA app) that returns the most relevant passages for a query by **combining lexical (BM25) and semantic (dense) retrieval**, optionally re-ranked. It is the retrieval engine that projects #01, #03, #04, #10 consume.

### 1.2 Problem it solves
- **Dense-only** retrieval misses exact terms, codes, acronyms, names.
- **Lexical-only** retrieval misses paraphrase and meaning.
- Teams need one **search API** with tunable fusion and transparent scoring for research/ablation.

### 1.3 Objectives
| Objective | Target |
|-----------|--------|
| Recall@20 | ≥ 0.9 on labelled set |
| Hybrid beats each single retriever | nDCG uplift demonstrated |
| Latency | retrieval p95 ≤ 150 ms (pre-rerank) |
| Transparency | return all component scores |

### 1.4 Features / use cases
Search API; score breakdown per result; pluggable fusion (RRF vs weighted); metadata filtering; as a retrieval backend for other projects; a research bench for fusion/ablation.

---

## 2. Requirements
### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Index documents (text + metadata). |
| F2 | `search(query, k, filters, mode)` where mode ∈ {lexical, dense, hybrid}. |
| F3 | Fuse rankings via RRF or weighted sum. |
| F4 | Optional cross-encoder re-rank. |
| F5 | Return per-result component scores. |
| F6 | Metadata filtering. |

### 2.2 Non-functional
| ID | Requirement |
|----|-------------|
| N1 | p95 ≤ 150 ms pre-rerank; ≤ 400 ms with rerank. |
| N2 | 10M+ docs; HNSW ANN. |
| N3 | Deterministic, reproducible scoring for research. |
| N4 | Observability: log component scores + timings. |

---

## 3. Architecture
```mermaid
flowchart LR
    Q[Query] --> IG[Input guardrails]
    IG --> P[Query normalize/expand]
    P --> L[BM25 search]
    P --> D[Dense ANN search]
    L --> F[Fusion RRF / weighted]
    D --> F
    F --> R[Optional cross-encoder rerank]
    R --> OG[Output guardrails]
    OG --> RES[Ranked results + scores]
    subgraph Index[Offline indexing]
        DOC[Docs] --> CK[Chunk] --> E[Embed] --> VDB[(Vector store)]
        CK --> BI[(BM25 index)]
    end
```

---

## 4. Module-by-Module
| Module | Responsibility | In | Out |
|--------|----------------|----|-----|
| Indexer | chunk + embed + dual-index | docs | vectors + inverted index |
| BM25 retriever | lexical top-k | query | scored ids |
| Dense retriever | ANN top-k | query vector | scored ids |
| Fusion | merge rankings | two lists | fused list |
| Re-ranker | cross-encoder reorder | query+cands | reordered |
| Scorer/formatter | attach all scores | results | API payload |
| Guardrails | query/result safety | query/results | safe |

---

## 5. Tech Stack
Vector store (Qdrant/pgvector/Milvus) · BM25 (OpenSearch / `rank_bm25`) · embeddings (bge/e5) · cross-encoder (`bge-reranker`) · FastAPI · eval with BEIR-style metrics.

---

## 6. Data & Schema
```mermaid
erDiagram
    DOCUMENT ||--o{ CHUNK : has
    CHUNK ||--|| EMBEDDING : has
    DOCUMENT { uuid id PK; string title; jsonb metadata; timestamp created_at }
    CHUNK { uuid id PK; uuid document_id FK; text content; int position; jsonb metadata }
    EMBEDDING { uuid chunk_id PK; vector v; string model; int dim }
```
Vector index: HNSW, cosine. BM25 over `content`. Metadata filterable fields declared per deployment.

---

## 7. API
### `POST /index`
`{ "documents": [{ "id": "...", "content": "...", "metadata": {...} }] }` → `202 {indexed: n}`

### `POST /search`
```jsonc
{ "query": "reset VPN token", "k": 20, "mode": "hybrid",
  "fusion": { "method": "rrf", "rrf_k": 60 }, "rerank": true, "filters": {"dept":"IT"} }
```
```jsonc
// 200
{ "results": [
  { "chunk_id":"...", "content":"...", "score_lexical":11.2, "score_dense":0.78,
    "score_fused":0.031, "score_rerank":0.95, "metadata":{...} } ],
  "timing_ms": { "lexical": 18, "dense": 22, "fusion": 1, "rerank": 120 } }
```

---

## 8. Retrieval Internals  ⭐

### 8.1 Retrieval data
- Unit: chunk (text + metadata). Indexed in **two** structures: inverted index (BM25) and vector index (dense).
- Chunking configurable; default 512 tokens / 64 overlap.
- Embedding: bi-encoder, query and chunk in the same space.

### 8.2 Techniques (this project exists to compare them)
| Technique | Mechanism | Strength |
|-----------|-----------|----------|
| **BM25** | TF-IDF-style term scoring with length normalization (params `k1`, `b`). | exact terms, rare tokens |
| **Dense bi-encoder** | cosine similarity in embedding space; ANN via HNSW. | semantic/paraphrase |
| **RRF fusion** | `Σ 1/(k+rank)`; rank-based, no score normalization. | robust default |
| **Weighted fusion** | `α·norm(dense) + (1−α)·norm(lexical)`; needs min-max/z-norm. | tunable, score-sensitive |
| **Cross-encoder rerank** | joint (query,chunk) scoring. | precision@k |

### 8.3 BM25 scoring (reference)
```
score(q,d) = Σ_t IDF(t) · ( f(t,d)·(k1+1) ) / ( f(t,d) + k1·(1 − b + b·|d|/avgdl) )
```
`k1∈[1.2,2.0]`, `b≈0.75`. Tuning `k1/b` is part of the ablation.

### 8.4 Shape of a result
```jsonc
{ "chunk_id":"c_12", "score_lexical":11.2, "score_dense":0.78,
  "score_fused":0.031, "score_rerank":0.95, "content":"...", "metadata":{"dept":"IT"} }
```

### 8.5 Fusion decision
```mermaid
flowchart TD
    A[Two ranked lists] --> B{Scores comparable?}
    B -->|no / robust default| RRF[RRF: rank-based]
    B -->|yes, tuned| W[Weighted: normalize then combine]
    RRF --> C[Fused top-N]
    W --> C
```

### 8.6 Ablation plan
Sweep: `mode` (lexical/dense/hybrid); fusion (RRF vs weighted, `α`, `rrf_k`); `k1/b`; rerank on/off; k. Metrics: nDCG@10, recall@{10,20,100}, MRR — BEIR-style (Thakur et al., 2021).

---

## 9. Guardrails Internals  ⭐

### 9.1 Placement
```mermaid
flowchart LR
    Q[Query] --> I1[Length/charset check]
    I1 --> I2[Injection scan - block control phrases in query]
    I2 --> I3[Filter authorization]
    I3 --> S[Search]
    S --> O1[Source allowlist / ACL filter on results]
    O1 --> O2[PII scrub in returned snippets/logs]
    O2 --> R[Results]
```

### 9.2 Input guardrails
| Guardrail | Mechanism | On violation |
|-----------|-----------|--------------|
| Length/charset | bound query length, strip control chars | 400 |
| Injection scan | the *search query* can carry injection when results feed an LLM downstream; detect override phrases/encoded payloads | sanitize |
| Filter authorization | caller may only filter within permitted metadata values | 403 |

### 9.3 Output guardrails
| Guardrail | Mechanism | On violation |
|-----------|-----------|--------------|
| Source allowlist / ACL | drop results the caller can't access (mandatory filter applied inside retriever) | filter |
| PII scrub | mask PII in returned snippets per policy | redact |
| Determinism check | stable tie-breaking so research runs reproduce | sort by (score, id) |

### 9.4 Failure handling
Dense store down → lexical-only degraded mode (flagged); reranker down → return fused order (flagged).

---

## 10. Workflow
```mermaid
sequenceDiagram
    actor C as Caller
    participant API
    participant L as BM25
    participant D as Dense
    participant RR as Reranker
    C->>API: POST /search
    API->>L: lexical top-k
    API->>D: dense top-k
    L-->>API: list A
    D-->>API: list B
    API->>API: fuse(A,B)
    opt rerank
      API->>RR: rerank(query, fused)
      RR-->>API: reordered
    end
    API-->>C: results + per-component scores + timings
```

## 10b. Backend Design
- **Service:** stateless Search Service (FastAPI); separate async Indexing workers.
- **Scaling:** replicate search; vector store + BM25 as managed/replicated stores.
- **Lifecycle:** guardrails → parallel lexical+dense → fuse → optional rerank → guardrails → response with timings.
- **Cross-cutting:** rate limit, per-component timing metrics, reproducible seeds, degraded modes.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Search box + mode toggle | pick lexical/dense/hybrid, fusion method, rerank on/off |
| Results list | ranked snippets with **score breakdown chips** (lexical/dense/fused/rerank) |
| Filters panel | metadata filters within authorized values |
| Ablation/compare view (research) | run two modes side-by-side, show nDCG/recall on a labelled set |

Frontend↔backend: calls `/search` and `/index`; renders component scores; compare-view issues parallel requests with different `mode`/`fusion`. State: Idle→Loading→Results→Error.

---

## 11–12. Install / Deploy
Env: `VECTOR_DB_URL`, `BM25_URL`, `EMBEDDING_MODEL`, `RERANKER_MODEL`, `RRF_K`, `HYBRID_ALPHA`. Local docker-compose; prod = search replicas + managed stores + metrics dashboards.

---

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | exact acronym query | BM25 surfaces it; hybrid keeps it |
| T2 | paraphrase query | dense surfaces it; hybrid keeps it |
| T3 | hybrid vs each single mode on labelled set | hybrid nDCG ≥ both |
| T4 | filtered search beyond authorization | 403 / filtered |
| T5 | two identical runs | identical ordering (determinism) |
| T6 | dense store down | lexical degraded mode flagged |

Eval harness: BEIR-style metrics (Thakur et al., 2021).

---

## 14. Results, Limitations, Improvements
**Results:** hybrid+rerank dominates single retrievers on nDCG/recall. **Limitations:** rerank latency; fusion weight sensitivity; chunking effects. **Improvements:** fine-tuned embeddings (#23), trained re-ranker (#24), MMR diversity, query transforms (#08).

## 15. Conclusion & References
A transparent, tunable hybrid retrieval service and research bench. See `RESEARCH_PROPOSAL.md` for verified citations.

> Cross-refs: consumed by #01/#03/#04/#10; extended by #08/#23/#24.
