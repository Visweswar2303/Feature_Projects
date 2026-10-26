# Semantic-Memory Agent

> **Category:** Memory and State
> **Project #15** · Catalogue slug: `semantic-memory-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Give an agent **semantic memory**: durable, deduplicated **facts** distilled from interactions
("the user is vegetarian", "project X ships in Q3"), as opposed to episodic event records (#14).
The agent extracts facts, resolves conflicts/contradictions, and recalls relevant facts to ground
future responses.

### 1.2 Problem it solves
- Episodic memory stores events; many uses need *distilled knowledge*, not raw episodes.
- Facts must be kept consistent (no "vegetarian" + "loves steak" coexisting silently).

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Extraction precision | ≥ 90% extracted facts correct |
| Conflict resolution | contradictions detected + resolved ≥ 95% |
| Recall relevance | relevant facts injected ≥ 90% |
| Freshness | newer fact supersedes stale one |

### 1.4 Main features & use cases
- Fact extractor (interaction → atomic facts with subject/predicate/object).
- Consolidation (merge duplicates, resolve conflicts, version facts).
- Semantic recall (facts relevant to the current turn).
- Contradiction detection + update policy.

Use cases: personalization, user profiles, knowledge that must stay consistent over time.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Extract atomic facts from interactions. |
| F2 | Store facts (normalized, embedded, versioned). |
| F3 | Detect conflicts with existing facts. |
| F4 | Resolve conflicts (supersede/merge/flag). |
| F5 | Recall relevant facts for a turn. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Consistency | no silent contradictions. |
| N2 | Provenance | each fact links to its source. |
| N3 | Privacy | sensitive facts gated. |
| N4 | Observability | fact changes auditable. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    I[Interaction] --> EXT[Fact extractor]
    EXT --> CONF{Conflict with store?}
    CONF -->|yes| RES[Resolve: supersede/merge/flag]
    CONF -->|no| ADD[Add fact]
    RES --> STORE[(Fact store: normalized + versioned)]
    ADD --> STORE
    Q[Turn] --> REC[Semantic recall]
    STORE -. query .-> REC
    REC --> INJ[Inject facts]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `FactExtractor` | Interaction → atomic facts. | text | facts |
| `Normalizer` | Canonicalize subject/predicate/object. | fact | normalized fact |
| `ConflictResolver` | Detect + resolve contradictions. | fact, store | decision |
| `FactStore` | Versioned fact storage + recall. | facts | matches |
| `Recaller` | Relevant-fact retrieval. | query | facts |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Store | Postgres (+ pgvector) | facts + embeddings + versions |
| LLM | capable model | extraction + conflict judgment |
| Optional | knowledge graph | relational facts |

---

## 6. State & Data Schema
```python
@dataclass
class Fact:
    id: str
    subject: str
    predicate: str
    object: str
    confidence: float
    source_id: str          # provenance
    version: int
    valid_from: datetime
    superseded_by: str | None
    embedding: list[float]
```

---

## 7. Tool / API Documentation
```
learn(interaction) -> {added: [...], updated: [...], conflicts: [...]}
recall_facts(query, k=8) -> list[Fact]
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Learn cycle
1. Extract atomic facts from the interaction (subject/predicate/object + confidence + source).
2. Normalize + embed.
3. For each: check for an existing fact about the same subject/predicate.
   - No conflict → add.
   - Conflict → resolve: newer/higher-confidence **supersedes** (old versioned, not deleted);
     compatible → **merge**; ambiguous → **flag** for review.
4. Recall relevant facts on each turn and inject.

### 8.2 Versioning
Facts are never hard-overwritten — superseded facts keep `superseded_by` so history + provenance
survive (auditability).

### 8.3 Shape of a conflict (concrete)
```
existing: (user, diet, vegetarian) v1 conf 0.8
new:      (user, diet, vegan)      conf 0.9  (newer, higher conf)
-> supersede: v1.superseded_by=v2; recall returns vegan
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `k` | 8 | facts per turn |
| `min_confidence` | 0.5 | discard low-confidence extractions |
| conflict policy | newer+confidence wins | deterministic resolution |

---

## 9. Guardrails Internals  *(expanded)*
- **Contradiction detection:** no two active facts may contradict; resolution is explicit + logged.
- **False-memory guard:** low-confidence or unsupported extractions are dropped or flagged, not stored.
- **Provenance requirement:** every fact links to a source; unsourced "facts" are rejected.
- **Privacy:** sensitive facts tagged; recall/visibility gated by policy.
- **Poisoning defense:** facts extracted from untrusted tool output get lower trust + review (#41).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant E as Extractor
    participant R as Resolver
    participant S as FactStore
    U->>A: interaction
    A->>E: extract facts
    E->>R: candidate facts
    R->>S: add / supersede / merge
    U->>A: later turn
    A->>S: recall relevant facts
    S-->>A: facts (consistent)
```

---

## 11. Installation & Configuration
- **Deps:** Postgres+pgvector, LLM SDK, `pytest`.
- **Env:** `FACT_RECALL_K`, `MIN_CONFIDENCE`, `CONFLICT_POLICY`, `PII_POLICY`.

---

## 12. Execution & Deployment
- Online recall; async extraction/consolidation; per-user namespacing + retention policy.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Extraction of atomic fact | correct S/P/O |
| T2 | Unit | Low-confidence fact | dropped |
| T3 | Integration | Contradictory new fact | supersedes, versioned |
| T4 | Integration | Compatible facts | merged |
| T5 | Integration | Recall after update | returns current fact |
| T6 | Privacy | Sensitive fact | gated recall |

---

## 14. Results, Limitations, Improvements
- **Results:** consistent, provenance-tracked knowledge about users/world that grounds responses.
- **Limitations:** extraction/normalization errors; conflict policy edge cases.
- **Improvements:** KG-RAG backing; consolidation job (#18); shared multi-agent facts (#19).

---

## 15. Conclusion & References
Semantic memory distills interactions into consistent, versioned, sourced facts — the agent's
durable knowledge layer, kept contradiction-free. **References:** knowledge-base construction,
memory consolidation; sibling **#14** (episodic), **#18** (consolidation), **#19** (shared).
