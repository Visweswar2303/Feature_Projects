# Semantic Cache

> **Category:** Routing & Optimization · **Project #47** · slug `route-semantic-cache`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Cache LLM answers by **semantic similarity** — if a new query is close enough to a past one, return the cached answer instead of calling the LLM — cutting cost and latency (GPT Semantic Cache; Regmi & Pun, 2024).
**Problem:** exact-match caches miss paraphrases; many queries are semantically repeated. **Objectives:** high cache-hit rate without serving wrong answers; tunable similarity threshold.
**Use cases:** cost/latency reduction for any LLM/RAG app; FAQ-heavy assistants.

## 2. Requirements
**Functional:** embed query; nearest-neighbor lookup in cache; return cached answer if similarity ≥ threshold else call LLM + store; TTL/invalidation. **Non-functional:** stale-answer avoidance, threshold tuning, privacy in cache.

## 3. Architecture
```mermaid
flowchart LR
    Q[Query] --> E[Embed]
    E --> NN[Nearest-neighbor cache lookup]
    NN --> HIT{sim ≥ threshold?}
    HIT -->|yes| RET[Return cached answer]
    HIT -->|no| LLM[Call LLM]
    LLM --> STORE[Store query embed + answer]
    STORE --> RET2[Return answer]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Embedder | embed incoming query |
| Cache store | vector index of (query embedding → answer) |
| Similarity gate | threshold decision for hit/miss |
| LLM caller | on miss, generate + store |
| Invalidator | TTL / manual / content-change invalidation |

## 5. Tech Stack
Embedding model · vector store (e.g. Redis/FAISS) · LLM · semantic-cache pattern (Regmi & Pun, 2024).

## 6. Data & Schema
```mermaid
erDiagram
    CACHE_ENTRY { uuid id PK; text query; vector q_v; text answer; timestamp created_at; int hits; timestamp expires_at }
```

## 7. API
`POST /ask {query}` → `{answer, cache_hit, similarity}` · `DELETE /cache` (invalidate).

## 8. Retrieval Internals  ⭐ (the cache IS retrieval)
### 8.1 Role
The cache is a **nearest-neighbor retrieval** over past queries. Hit/miss is a similarity-threshold decision — the central mechanism.
| Technique | Role |
|-----------|------|
| ANN cache lookup | find most similar past query |
| Similarity threshold | decide hit vs miss |
| Embedding choice | determines what counts as "similar" |
### 8.2 Shape
```jsonc
{ "query":"how do I reset my password","nearest":"password reset steps","similarity":0.91,"cache_hit":true }
```
### 8.3 Ablation
threshold sweep (hit-rate vs wrong-answer rate); embedding model; TTL effect; cost/latency savings.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> G1[Similarity threshold - avoid false hits]
    G1 --> HIT{Hit?}
    HIT -->|yes| G2[Staleness/TTL check]
    G2 --> G3[Privacy check - don't serve another user's sensitive answer]
    G3 --> RET[Return]
    HIT -->|no| LLM[Generate + store]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Threshold tuning** | set similarity high enough to avoid serving a subtly-wrong cached answer |
| Staleness/TTL | expire entries; invalidate when underlying data changes (critical for RAG) |
| Privacy/isolation | don't serve user-A's personalized/sensitive answer to user-B; scope cache per user/tenant where needed |
| Content-change invalidation | tie cache to corpus version so stale RAG answers aren't served |

**Failure handling:** borderline similarity → treat as miss (call LLM); data changed → invalidate affected entries.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant C as Cache
    participant LLM
    U->>C: query
    C->>C: embed + NN lookup
    alt hit (sim ≥ τ, fresh, allowed)
      C-->>U: cached answer
    else miss
      C->>LLM: generate
      LLM-->>C: answer
      C->>C: store (embed, answer, TTL)
      C-->>U: answer
    end
```

## 10b. Backend Design
Embedding + vector cache (Redis/FAISS); similarity gate; TTL + invalidation hooks (tie to corpus version for RAG); per-user/tenant scoping where sensitive; metrics (hit-rate, savings).

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Query box | input |
| Cache indicator | hit/miss + similarity shown |
| Savings dashboard | hit-rate, cost/latency saved |
| Threshold/TTL controls | tune cache behavior |

State: Idle→Lookup→Hit/Miss→Answered.

## 11–12. Install/Deploy
Env: `EMBEDDING_MODEL`, `SIMILARITY_THRESHOLD`, `CACHE_TTL`, `CACHE_SCOPE` (global/user/tenant). Vector cache store.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | paraphrase of cached query | cache hit, correct answer |
| T2 | subtly different query | miss (threshold protects) |
| T3 | stale entry after data change | invalidated, regenerated |
| T4 | user-specific sensitive answer | not served cross-user |
| T5 | threshold sweep | hit-rate vs wrong-answer trade-off |
| T6 | cost/latency | measurable savings |

## 14. Results, Limitations, Improvements
**Results:** semantic cache yields high hit-rate + major cost/latency savings on repetitive traffic. **Limitations:** threshold sensitivity (false hits); staleness in dynamic data; privacy scoping. **Improvements:** adaptive thresholds, per-domain embeddings, cache in front of router (#46) and RAG (#01).

## 15. Conclusion & References
Semantic caching as retrieval, with threshold, staleness, and privacy guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: fronts #46 and RAG #01; retrieval #02.
