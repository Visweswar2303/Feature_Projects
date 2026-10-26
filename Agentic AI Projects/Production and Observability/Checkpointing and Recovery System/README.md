# Checkpointing & Recovery System

> **Category:** Production and Observability
> **Project #49** · Catalogue slug: `checkpoint-recovery`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build the system that **durably persists agent state** so long runs survive crashes, restarts, and
pauses — and can **resume exactly where they left off** (or rewind to an earlier point / "time
travel"). It's the durability backbone for long-horizon agents (#34–#38), HITL pauses (#39), and
daemons (#35).

### 1.2 Problem it solves
- Long/expensive agent runs lost to a crash waste time and money.
- HITL pauses, daemons, and multi-day tasks need state that outlives the process.
- Debugging benefits from rewinding to a prior state and branching.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Durable resume | resume after crash with identical outcome |
| Idempotent recovery | no duplicated side effects on resume |
| Time-travel | rewind to any checkpoint; branch |
| Low overhead | checkpointing cost bounded |

### 1.4 Main features & use cases
- Checkpoint agent state at each node/step (ties to #05).
- Durable store with versioned checkpoints per thread.
- Crash recovery: resume from the last good checkpoint.
- Time-travel: rewind/branch from an earlier checkpoint.
- Partial-side-effect handling for safe resume.

Use cases: long-horizon/autonomous agents, HITL pauses, daemons, debugging/branching.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Serialize + persist agent state at checkpoints. |
| F2 | Version checkpoints per run/thread. |
| F3 | Resume from the latest (or chosen) checkpoint. |
| F4 | Rewind/branch to an earlier checkpoint. |
| F5 | Handle side effects idempotently on resume. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Durability | survives crash/restart. |
| N2 | Integrity | state validated; corrupt checkpoint refused. |
| N3 | Idempotency | resume doesn't re-apply completed side effects. |
| N4 | Performance | efficient (incremental) checkpoints. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    STEP[Agent node/step] --> SER[Serialize state]
    SER --> VAL[Validate + version]
    VAL --> STORE[(Checkpoint store)]
    CRASH[Crash/restart] --> LOAD[Load last good checkpoint]
    LOAD --> IDEMP[Reconcile side effects]
    IDEMP --> RESUME[Resume run]
    STORE --> TT[Time-travel: rewind/branch]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Serializer` | State → bytes (schema-validated). | state | blob |
| `CheckpointStore` | Versioned durable storage. | checkpoints | persisted |
| `Resumer` | Load + continue run. | thread_id | resumed state |
| `SideEffectReconciler` | Idempotent recovery. | checkpoint + external state | safe resume |
| `TimeTravel` | Rewind/branch. | checkpoint id | new thread |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Graph | LangGraph checkpointer (#05) | per-node checkpoints |
| Store | Postgres / Redis / SQLite | durable + versioned |
| Serialization | schema + versioned | forward-compat |
| Idempotency | keys / external-state checks | safe resume |

---

## 6. State & Data Schema
```python
@dataclass
class Checkpoint:
    thread_id: str
    seq: int
    parent_seq: int | None    # branching
    state_blob: bytes
    node: str
    side_effects: list[str]   # applied effect ids (for idempotency)
    ts: datetime
```
Store: `checkpoints(thread_id, seq, parent_seq, node, state, side_effects JSON, ts)`.

---

## 7. Tool / API Documentation
```
checkpoint(thread_id, state, node) -> seq
resume(thread_id, at_seq=latest) -> state
rewind(thread_id, to_seq) -> new branch thread
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *durability mechanics in place of a reasoning loop*

### 8.1 Checkpoint-and-resume
1. After each node/step, serialize + validate the state and persist a versioned checkpoint (with the
   set of side-effect ids already applied).
2. On crash/restart, **load the last good checkpoint** for the thread.
3. **Reconcile side effects:** before re-running, check which effects already happened (via
   idempotency keys / external-state query) so a resume doesn't re-send an email or re-charge a card.
4. **Resume** the run from that node.

### 8.2 Time-travel / branching
Because checkpoints are versioned with parent links, you can **rewind** to an earlier state and
**branch** a new run — invaluable for debugging ("what if step 5 had chosen differently?").

### 8.3 Shape of recovery (concrete)
```
run crashes after step 6 (which sent email id=E1, recorded in checkpoint)
restart -> load seq6 -> reconcile: E1 already sent (skip) -> resume at step 7
```

### 8.4 Tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| checkpoint freq | per node | finest resume granularity |
| serialization | incremental where possible | overhead |
| retention | per thread policy | storage |

---

## 9. Guardrails Internals  *(expanded)*
- **State-corruption guard:** checkpoints are schema-validated on write + read; a corrupt/unreadable
  checkpoint is refused and resume falls back to the last valid one (never resume on garbage).
- **Idempotent resume:** side-effect reconciliation prevents duplicate external actions on recovery
  (the classic "resumed and charged twice" bug) — ties to idempotency keys in #23/#35.
- **Partial-side-effect handling:** if a crash occurred mid-side-effect, reconcile determines whether
  it completed; ambiguous → escalate (HITL #39) rather than blindly re-run.
- **Versioning/forward-compat:** state schema versioned so old checkpoints remain resumable after code changes.
- **Branch isolation:** time-travel branches get new thread ids; they don't mutate the original history.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant C as Checkpointer
    participant S as Store
    loop each step
        A->>C: state + applied effects
        C->>S: versioned checkpoint
    end
    note over A: crash
    A->>C: resume(thread)
    C->>S: load last good
    C->>C: reconcile side effects
    C-->>A: resume state
```

---

## 11. Installation & Configuration
- **Deps:** LangGraph checkpointer (#05), durable store, serialization, `pytest`.
- **Env:** `CHECKPOINT_STORE_URL`, `CHECKPOINT_FREQ`, `RETENTION_POLICY`.

---

## 12. Execution & Deployment
- Durable store (Postgres/Redis) in prod; resume workers on restart; expose rewind/branch for debugging.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Serialize/deserialize state | round-trip equal |
| T2 | Unit | Corrupt checkpoint | refused, fallback |
| T3 | Integration | Crash + resume | identical continuation |
| T4 | Safety | Resume after side effect | not re-applied (idempotent) |
| T5 | Integration | Rewind + branch | new thread, original intact |
| T6 | Safety | Mid-side-effect crash | reconciled or escalated |

---

## 14. Results, Limitations, Improvements
- **Results:** crash-resilient, resumable, time-travellable agent runs with safe side-effect handling.
- **Limitations:** serialization cost on large state; side-effect reconciliation is app-specific.
- **Improvements:** incremental/diff checkpoints; distributed checkpointing; integrate HITL (#39) + daemon (#35).

---

## 15. Conclusion & References
Checkpointing makes long agent runs durable and resumable — with idempotent, corruption-safe recovery
and time-travel — the foundation for long-horizon and paused agents. **References:** LangGraph
checkpointers/time-travel, workflow durability (Temporal-style), idempotency; sibling **#05** (state
machine), **#39** (HITL), **#35** (daemon), **#34** (autonomous).
