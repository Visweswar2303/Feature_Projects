# Freshness-Aware RAG

> **Category:** RAG & Knowledge Systems · **Project #10** · slug `freshness-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** RAG that blends a **static corpus with live/recent data** (web, news, recent tickets) and **recency-weights** retrieval, so answers reflect the latest facts and cite source dates.
**Problem:** static RAG answers go stale; the model can't tell old from new; conflicting sources aren't reconciled. **Objectives:** prefer fresh+trusted sources, refuse/flag stale answers, cite recency.
**Use cases:** news/market Q&A, status dashboards, policy-that-changes, support over evolving docs.

## 2. Requirements
**Functional:** ingest timestamped corpus; optional live web/API fetch (WebGPT-style browsing; Nakano et al., 2021); time-decay re-ranking; source-trust scoring; dedup across sources; date-aware citations. **Non-functional:** bounded live-fetch latency; trust/recency configurable; conflict handling.

## 3. Architecture
```mermaid
flowchart LR
    Q[Question] --> IG[Guardrails]
    IG --> SR[Static retrieval]
    IG --> LR[Live fetch - web/API optional]
    SR --> VDB[(Vector store - timestamped)]
    SR --> M[Merge + dedup]
    LR --> M
    M --> TR[Time-decay + trust re-rank]
    TR --> GEN[Generate w/ dated citations]
    GEN --> OG[Guardrails: staleness, trust]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Static retriever | hybrid retrieval over timestamped corpus |
| Live fetcher | optional web/API browse for fresh info |
| Merger/dedup | combine + de-duplicate near-identical facts across sources |
| Recency+trust reranker | re-score by freshness and source trust |
| Generator | answer with per-source dates |
| Guardrails | staleness refusal, source-trust gating, conflict flagging |

## 5. Tech Stack
Vector store with timestamp metadata · web/search API for live fetch · reranker with time-decay · trust registry · RAG orchestration.

## 6. Data & Schema
```mermaid
erDiagram
    SOURCE ||--o{ DOCUMENT : provides
    DOCUMENT ||--o{ CHUNK : has
    SOURCE { uuid id PK; string name; float trust_score; string type }
    DOCUMENT { uuid id PK; uuid source_id FK; string title; timestamp published_at; timestamp fetched_at }
    CHUNK { uuid id PK; uuid document_id FK; text content; vector v; timestamp effective_date }
```

## 7. API
`POST /ask {question, allow_live:true, as_of?}` → `{answer, citations:[{source,date,trust}], freshness, conflicts[], refused}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- Every chunk carries a **date** (`effective_date`) and a **source trust score**. Retrieval returns these so ranking and citations can use them.
- Optional **live results** fetched at query time, normalized into the same chunk shape with `fetched_at`.
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Hybrid static retrieval | base recall (reuse #02) |
| Live fetch / browsing | fresh info beyond corpus (Nakano et al., 2021) |
| Time-decay re-ranking | boost recent, penalize stale |
| Trust weighting | weight by source credibility |
| Cross-source dedup | collapse duplicates; detect conflicts |
### 8.3 Recency + trust scoring
```
final_score = sim(q,d) · trust(source) · exp(−λ · age_days(d))   # λ tunes decay rate
```
```mermaid
flowchart TD
    C[Candidates: static + live] --> S[score = sim · trust · decay]
    S --> D[Dedup near-duplicates]
    D --> K{Conflicting facts across dates?}
    K -->|yes| FLAG[Flag conflict, prefer newest trusted]
    K -->|no| TOP[Top-N]
    FLAG --> TOP
```
### 8.4 Shape of retrieved record
```jsonc
{ "chunk_id":"c_2","content":"...","sim":0.8,"trust":0.9,
  "effective_date":"2026-09-01","age_days":55,"final_score":0.61,"source":"news.example" }
```
### 8.5 Ablation
decay λ sweep; trust weighting on/off; live-fetch on/off; conflict-resolution policy (newest vs most-trusted).

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan - esp. live/web content]
    I1 --> I2[Source allowlist / trust floor for live fetch]
    I2 --> PIPE[Retrieve static+live]
    PIPE --> O1[Staleness check vs as_of / freshness threshold]
    O1 --> O2[Conflict detection + disclosure]
    O2 --> O3[Dated citations required]
    O3 --> O4[Refuse/flag if only stale/low-trust evidence]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Staleness gate** | if best evidence older than freshness threshold (or `as_of`), flag/refuse |
| Source-trust floor | drop live sources below trust threshold; allowlist domains |
| Conflict disclosure | if sources disagree, surface both with dates, prefer newest-trusted |
| Indirect-injection defense | live/web content is untrusted; scan + wrap (Greshake et al., 2023) |
| Dated citations | every citation carries a date + source |

**Failure handling:** only stale/low-trust evidence → refuse or answer with explicit "as of <date>, possibly outdated" flag.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant S as Static
    participant L as Live
    participant RR as Recency+Trust Rerank
    participant LLM
    U->>API: /ask(question, allow_live=true)
    API->>S: static retrieve
    API->>L: live fetch (trusted sources)
    S-->>API: dated chunks
    L-->>API: fresh chunks
    API->>RR: score = sim·trust·decay, dedup, conflict
    RR-->>API: top-N
    API->>LLM: answer w/ dated citations
    LLM-->>API: answer + freshness + conflicts
    API-->>U: answer
```

## 10b. Backend Design
Static retrieval always; live fetch behind a trusted-source allowlist + timeout + cache. Reranker applies decay+trust. Conflict detector compares claims across sources. Live content treated as untrusted input.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Answer + freshness badge | "as of <date>" indicator |
| Dated citation list | source, date, trust shown |
| Conflict panel | when sources disagree, show both with dates |
| Live toggle / as-of picker | enable browsing; time-travel queries |

Frontend↔backend: `/ask` with `allow_live`/`as_of`; render freshness badge + conflicts. State: Idle→Retrieving(+Live)→Answered/Flagged/Refused.

## 11–12. Install/Deploy
Env: `DECAY_LAMBDA`, `FRESHNESS_THRESHOLD_DAYS`, `TRUST_FLOOR`, `LIVE_SOURCE_ALLOWLIST`, `SEARCH_API_KEY`. Live fetch cached + timed out; trust registry maintained.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | question with recent answer | fresh source preferred, dated citation |
| T2 | only stale evidence | staleness flag/refusal |
| T3 | conflicting old vs new sources | newest-trusted preferred, conflict disclosed |
| T4 | low-trust live source | dropped below trust floor |
| T5 | malicious injected web page | indirect injection neutralized |
| T6 | `as_of` past date | answer reflects that point in time |

## 14. Results, Limitations, Improvements
**Results:** recency+trust reranking improves freshness and conflict handling vs static RAG. **Limitations:** live-fetch latency/reliability; trust-score maintenance; decay tuning. **Improvements:** learned trust scoring, event-driven re-index, corrective retrieval (#29), semantic cache with TTL (#47).

## 15. Conclusion & References
Freshness- and trust-aware RAG with staleness and conflict guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: retrieval #02; indirect injection (Greshake 2023); cache TTL #47; corrective retrieval #29.
