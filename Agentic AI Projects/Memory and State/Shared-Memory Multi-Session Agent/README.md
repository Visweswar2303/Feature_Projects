# Shared-Memory Multi-Session Agent

> **Category:** Memory and State
> **Project #19** · Catalogue slug: `shared-memory-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **shared memory store** that multiple agents and/or sessions can **safely read and write
concurrently**. This is the memory substrate for multi-agent systems (#27–#33) and for a single
user's many parallel sessions: it provides consistency, access scoping, and conflict handling so
concurrent writers don't corrupt or leak each other's data.

### 1.2 Problem it solves
- Multi-agent and multi-session setups need shared state, but naive sharing causes races,
  lost updates, stale reads, and cross-scope leakage.
- A principled shared store gives concurrency control + access boundaries.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Consistency | read-after-write consistency guaranteed |
| No lost updates | concurrent writes serialized/merged correctly |
| Isolation | agents only see their authorized scope |
| Low contention | fine-grained locking / versioning |

### 1.4 Main features & use cases
- Shared store with versioned records (optimistic concurrency).
- Access scopes (per-agent / per-team / global) with authorization.
- Conflict handling (CAS / merge / last-writer-with-version).
- Per-agent memory *views* over the shared store.

Use cases: multi-agent blackboards (#31), shared team knowledge (#29), a user's parallel sessions.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Read/write records with version stamps. |
| F2 | Enforce access scopes + authorization per record. |
| F3 | Serialize or merge concurrent writes (CAS). |
| F4 | Guarantee read-after-write consistency within a scope. |
| F5 | Provide per-agent filtered views. |
| F6 | Audit all writes (who/what/when). |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Concurrency | correct under parallel writers. |
| N2 | Isolation | no cross-scope leakage. |
| N3 | Performance | fine-grained locks; low contention. |
| N4 | Durability | writes persisted; survive restart. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    A1[Agent A] -->|read/write + version| STORE[(Shared memory store)]
    A2[Agent B] -->|read/write + version| STORE
    STORE --> AUTH[Access-scope check]
    STORE --> CAS[Version/CAS concurrency control]
    CAS --> CONF{Version conflict?}
    CONF -->|yes| MERGE[Merge / reject -> retry]
    CONF -->|no| COMMIT[Commit + audit]
    STORE --> VIEW[Per-agent filtered views]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `SharedStore` | Versioned read/write backend. | ops | records |
| `ScopeGuard` | Authorize by scope. | agent, record | allow/deny |
| `ConcurrencyControl` | CAS / locks / merge. | write + version | commit/conflict |
| `ViewBuilder` | Per-agent filtered view. | agent, store | view |
| `Auditor` | Record all writes. | write | audit entry |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Store | Postgres / Redis | versioned records, transactions |
| Concurrency | optimistic CAS / row locks | serialize writers |
| Auth | scope/ACL model | per-record access |

---

## 6. State & Data Schema
```python
@dataclass
class SharedRecord:
    key: str
    value: Any
    version: int
    scope: str              # agent:A | team:T | global
    owner: str
    updated_by: str
    updated_at: datetime

# write op uses compare-and-set:
write(key, value, expected_version) -> new_version | ConflictError
```
Audit: `audit(key, old_version, new_version, agent, ts)`.

---

## 7. Tool / API Documentation
```
read(agent, key) -> record | None        # scope-checked
write(agent, key, value, expected_version) -> new_version
view(agent, filter) -> list[SharedRecord]
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Concurrency model (optimistic CAS)
1. Agent reads a record (gets `version`).
2. Agent writes with `expected_version`.
3. Store commits only if `expected_version == current` → bump version; else **ConflictError** →
   agent re-reads + retries/merges. This prevents lost updates without coarse global locks.

### 8.2 Scoping
Every record has a scope; `ScopeGuard` ensures an agent only reads/writes records in its authorized
scopes. `view()` returns a filtered projection so an agent never even sees out-of-scope data.

### 8.3 Shape of a concurrent write (concrete)
```
A reads key=plan v3; B reads key=plan v3
A writes expected=3 -> commit v4
B writes expected=3 -> ConflictError -> B re-reads v4, merges, writes expected=4 -> v5
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| retry on conflict | 3 | bounded CAS retries |
| lock granularity | per-key | low contention |
| read consistency | read-your-writes | within scope |

---

## 9. Guardrails Internals  *(expanded)*
- **Concurrent-write guard:** CAS/version checks prevent lost updates; bounded retry on conflict.
- **Isolation guard:** scope/ACL enforced on every read/write; `view()` cannot leak other scopes.
- **Stale-read detection:** version mismatch on write surfaces staleness → retry.
- **Audit trail:** every write recorded (who/what/when) for traceability (ties to #43).
- **Poisoning containment:** one agent can't overwrite another's scoped memory; cross-agent writes
  require explicit shared scope + authorization.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant S as SharedStore
    A->>S: read(key) -> value, version
    A->>S: write(key, value, expected=version)
    alt version matches
        S-->>A: committed (version+1)
    else conflict
        S-->>A: ConflictError
        A->>S: re-read + retry/merge
    end
```

---

## 11. Installation & Configuration
- **Deps:** Postgres/Redis, auth model, `pytest`.
- **Env:** `STORE_URL`, `CAS_RETRIES`, `SCOPE_POLICY`.

---

## 12. Execution & Deployment
- Central service behind multi-agent orchestrator; transactions for commit; audit externalized.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | CAS with stale version | ConflictError |
| T2 | Unit | Scope check | out-of-scope denied |
| T3 | Concurrency | Two writers same key | one commits, other retries, no lost update |
| T4 | Integration | Per-agent view | only authorized records |
| T5 | Integration | Read-your-writes | sees own write |
| T6 | Audit | Write | audit entry recorded |

---

## 14. Results, Limitations, Improvements
- **Results:** safe concurrent shared memory with isolation, consistency, and audit.
- **Limitations:** CAS retries under high contention; merge semantics app-specific.
- **Improvements:** CRDTs for mergeable state; transactional multi-key writes; blackboard layer (#31).

---

## 15. Conclusion & References
Shared memory is the substrate multi-agent systems stand on: versioned concurrency control plus
scoped access gives safe, consistent, isolated collaboration. **References:** optimistic concurrency,
blackboard architectures, CRDTs; sibling **#27–#33** (multi-agent), **#31** (blackboard), **#43** (audit).
