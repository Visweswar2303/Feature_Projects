# Episodic-Memory Agent

> **Category:** Memory and State
> **Project #14** · Catalogue slug: `episodic-memory-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Give an agent **episodic memory**: the ability to store specific past events/interactions
("episodes") and recall the relevant ones in future turns or sessions. Each episode is a concrete,
timestamped record ("on 2026-03-01 the user asked X and we did Y"), recalled by relevance + recency.

### 1.2 Problem it solves
- Stateless agents forget everything between sessions.
- Users expect continuity ("as we discussed last week…").
- Episodic recall personalizes and contextualizes responses.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Recall relevance | recalled episodes relevant ≥ 90% |
| Recency balance | recent + relevant both weighted |
| No bloat | retrieve top-k only; store grows bounded |
| Privacy | PII handled per policy |

### 1.4 Main features & use cases
- Episode encoder (summarize an interaction into a storable record).
- Episodic store (vector + metadata: time, actors, salience).
- Recall (relevance × recency × salience) → inject into context.
- Decay/eviction of stale, low-salience episodes.

Use cases: personal assistants, long-running support, companions, cross-session continuity.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Encode an interaction into an episode record. |
| F2 | Store episodes with embeddings + metadata. |
| F3 | Recall top-k episodes by relevance + recency + salience. |
| F4 | Inject recalled episodes into the prompt. |
| F5 | Decay/evict stale low-salience episodes. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Scalability | millions of episodes; fast ANN recall. |
| N2 | Privacy | PII tagging + redaction/retention policy. |
| N3 | Quality | recall precision over raw recency. |
| N4 | Observability | what was recalled + why (scores). |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    I[Interaction] --> ENC[Episode encoder]
    ENC --> STORE[(Episodic store: vec + meta)]
    Q[New turn] --> REC[Recall: relevance x recency x salience]
    STORE -. query .-> REC
    REC --> INJ[Inject episodes into context]
    INJ --> GEN[Agent response]
    STORE --> DECAY[Decay/evict job]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `EpisodeEncoder` | Summarize interaction → record. | turn/session | episode |
| `EpisodicStore` | Persist + ANN search. | episodes | matches |
| `Recaller` | Score relevance×recency×salience. | query | top-k episodes |
| `ContextInjector` | Format episodes into prompt. | episodes | context block |
| `DecayJob` | Age out stale episodes. | store | pruned store |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Vector store | pgvector / FAISS / Chroma | episode embeddings |
| Metadata DB | Postgres | time, actors, salience, PII tags |
| Embeddings | bi-encoder | recall |
| Scheduler | cron/worker | decay job |

---

## 6. State & Data Schema
```python
@dataclass
class Episode:
    id: str
    ts: datetime
    actors: list[str]
    summary: str
    embedding: list[float]
    salience: float          # importance weight
    pii: bool
    last_recalled: datetime | None
```
Table: `episodes(id PK, ts, actors JSON, summary, embedding VECTOR, salience, pii, last_recalled)`.

---

## 7. Tool / API Documentation
```
remember(interaction) -> episode_id
recall(query, k=5, half_life_days=30) -> list[Episode]
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *memory mechanics in place of retrieval internals*

### 8.1 Recall scoring
`score = w_r * cos_sim(query, episode) + w_t * recency(ts, half_life) + w_s * salience`
Recency uses exponential decay with a configurable half-life; salience is set at encode time (and
can be bumped on recall).

### 8.2 Encode-store-recall cycle
1. After an interaction, encode a concise episode (not the raw transcript).
2. Store with embedding + metadata + salience.
3. On a new turn, recall top-k by the blended score and inject.
4. Periodically decay salience and evict below a floor.

### 8.3 Shape of one episode (concrete)
```
{ ts: 2026-03-01, actors: [user, agent],
  summary: "User prefers metric units; asked about Paris weather.",
  salience: 0.7, pii: false }
→ recalled on a later weather question in any unit context.
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `k` | 5 | enough context, not bloat |
| `half_life_days` | 30 | recency decay |
| weights (r,t,s) | 0.6/0.2/0.2 | relevance-led |
| `salience_floor` | 0.1 | eviction threshold |

---

## 9. Guardrails Internals  *(expanded)*
- **Write-validation:** only encode well-formed, non-empty episodes; dedupe near-identical ones.
- **PII handling:** tag PII at encode; redact or restrict recall per policy; honor retention limits.
- **Stale-episode decay:** time + salience decay prevents outdated memories dominating recall.
- **Memory-poisoning defense:** untrusted content (e.g., from tool output) isn't silently promoted
  to high-salience memory; recalled episodes are data, not instructions (ties to #41).
- **Recall transparency:** log which episodes were injected and their scores.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant S as EpisodicStore
    U->>A: new turn
    A->>S: recall(query)
    S-->>A: top-k episodes + scores
    A->>A: inject + respond
    A->>S: encode + store new episode
```

---

## 11. Installation & Configuration
- **Deps:** vector store, Postgres, embeddings, scheduler, `pytest`.
- **Env:** `RECALL_K`, `HALF_LIFE_DAYS`, `RECALL_WEIGHTS`, `SALIENCE_FLOOR`, `PII_POLICY`.

---

## 12. Execution & Deployment
- Online recall in the request path; decay as a background job; per-user namespacing.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Recency decay | older episode scores lower |
| T2 | Unit | Dedup near-identical | one stored |
| T3 | Integration | Cross-session recall | prior episode surfaced |
| T4 | Integration | Relevant-but-old vs irrelevant-recent | relevance wins with weights |
| T5 | Privacy | PII episode | redacted/restricted per policy |
| T6 | Integration | Decay job | stale low-salience evicted |

---

## 14. Results, Limitations, Improvements
- **Results:** cross-session continuity with relevance+recency recall.
- **Limitations:** summarization loses detail; salience is heuristic; recall errors.
- **Improvements:** consolidation into semantic facts (#15/#18); shared memory (#19); working-memory mgmt (#17).

---

## 15. Conclusion & References
Episodic memory lets an agent remember specific events and recall them by blended
relevance/recency/salience, enabling genuine continuity. **References:** generative-agents memory
stream; MemGPT; sibling **#15** (semantic), **#17** (working), **#18** (consolidation).
