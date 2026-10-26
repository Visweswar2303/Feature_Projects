# Audit-Trail & Explainability Agent

> **Category:** Safety Guardrails and HITL
> **Project #43** · Catalogue slug: `audit-trail-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build the layer that makes an agent's behavior **fully traceable and explainable**: every decision,
tool call, state change, and output is recorded with its **rationale**, in a **tamper-evident**,
**replayable** log. When an agent does something surprising, you can answer *what did it do, why, and
on what basis* — essential for debugging, compliance, and trust.

### 1.2 Problem it solves
- Agents are opaque: when one misbehaves, there's often no record of why it chose an action.
- Compliance/regulation requires provable, immutable decision trails.
- Reproducing a run for debugging needs a complete, ordered record.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Completeness | 100% of decisions/actions recorded (no silent steps) |
| Explainability | each decision carries a rationale |
| Integrity | tamper-evident (hash-chained) |
| Replayability | a run can be reconstructed from the log |

### 1.4 Main features & use cases
- Structured event capture (decision, action, observation, state-delta, output) with rationale.
- Tamper-evident log (hash chain / append-only).
- Replay engine (reconstruct a run deterministically).
- Query/explain interface ("why did it do X at step N?").

Use cases: compliance/regulated agents, incident forensics, debugging, trust/accountability.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Capture every decision/action/observation/state change. |
| F2 | Attach a rationale to each decision. |
| F3 | Store events in a tamper-evident, ordered log. |
| F4 | Replay a run from the log. |
| F5 | Answer "why/what" queries over a run. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Integrity | hash-chained; detect tampering. |
| N2 | Completeness | no un-logged decisions. |
| N3 | Privacy | PII redaction in logs per policy. |
| N4 | Performance | low-overhead capture. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    AGENT[Agent step] --> CAP[Capture: decision+rationale+action+state delta]
    CAP --> RED[PII redaction]
    RED --> HASH[Hash-chain append]
    HASH --> LOG[(Tamper-evident log)]
    LOG --> REPLAY[Replay engine]
    LOG --> QUERY[Explain/query interface]
    REPLAY --> RECON[Reconstructed run]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `EventCapturer` | Record each step + rationale. | agent events | event |
| `Redactor` | Strip/mask PII. | event | clean event |
| `HashChain` | Append with prev-hash link. | event | chained entry |
| `LogStore` | Durable append-only storage. | entries | log |
| `ReplayEngine` | Reconstruct a run. | log | run state sequence |
| `ExplainAPI` | Answer why/what queries. | query, log | explanation |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Capture | middleware/hooks on #05 nodes | per-step events |
| Integrity | SHA-256 hash chain / Merkle | tamper evidence |
| Store | append-only DB / WORM storage | immutability |
| Tracing | OTel spans (ties #48) | distributed trace |

---

## 6. State & Data Schema
```python
@dataclass
class AuditEvent:
    run_id: str
    seq: int
    kind: str                # decision|action|observation|state_delta|output
    content: dict
    rationale: str | None
    prev_hash: str
    hash: str                # H(prev_hash + content + rationale)
    ts: datetime
```
Tamper check: recompute the chain; any mismatch = tampering.

---

## 7. Tool / API Documentation
```
log(event) -> chained entry
verify(run_id) -> integrity ok?
replay(run_id) -> state sequence
explain(run_id, step) -> rationale + inputs that led to the action
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *trace mechanics in place of a reasoning loop*

### 8.1 Capture-at-every-step
The audit layer hooks each agent step (ideally at the state-machine nodes of #05): before/after each
decision it records the inputs, the chosen action, the **rationale**, and the resulting state delta.
The invariant: **no decision executes without a corresponding logged event** (no silent steps).

### 8.2 Tamper-evidence
Each event stores `hash = H(prev_hash + content + rationale)`, forming a chain. Altering any past
event breaks every subsequent hash, so tampering is detectable by recomputing the chain.

### 8.3 Replay
Because the log captures the ordered inputs + decisions, the run can be **reconstructed** step by
step for debugging ("show me the state at step 7 and why it called the refund tool").

### 8.4 Shape of an event (concrete)
```
seq 7, kind=decision, content={options:[refund,escalate], chosen:refund},
rationale="order within policy window; amount < auto-approve cap",
prev_hash=ab12..., hash=cd34...
```

### 8.5 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| capture granularity | per node/decision | completeness |
| rationale | required on decisions | explainability |
| retention | policy-driven | compliance |

---

## 9. Guardrails Internals  *(expanded)*
- **No-silent-steps guard:** the runtime refuses to execute a decision that wasn't logged — capture
  is mandatory, not best-effort.
- **Tamper-evidence:** hash-chaining (or Merkle/WORM storage) makes after-the-fact edits detectable;
  `verify()` proves integrity.
- **Rationale requirement:** decisions must carry a rationale; a decision without one is flagged.
- **PII redaction:** sensitive data masked in the log per policy (logs are long-lived) while keeping
  the record meaningful.
- **Replay integrity:** replay reconstructs from logged inputs; divergence signals missing/altered events.
- **Access control:** audit logs themselves are access-controlled and append-only (can't be quietly deleted).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant D as Audit layer
    participant L as Log
    loop each step
        A->>D: decision + rationale + action + state delta
        D->>D: redact PII + hash-chain
        D->>L: append entry
    end
    note over D,L: later: verify() / replay() / explain()
```

---

## 11. Installation & Configuration
- **Deps:** middleware hooks (#05), hashing, append-only store, OTel (optional, #48), `pytest`.
- **Env:** `AUDIT_STORE`, `REQUIRE_RATIONALE=true`, `PII_REDACTION`, `RETENTION_DAYS`.

---

## 12. Execution & Deployment
- Capture inline with low overhead; store to WORM/append-only backend; expose verify/replay/explain APIs.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Decision without log | execution refused |
| T2 | Unit | Tamper a past event | verify() detects break |
| T3 | Integration | Full run | complete ordered log |
| T4 | Integration | Replay | reconstructs run state |
| T5 | Integration | Explain step N | returns rationale + inputs |
| T6 | Privacy | PII in event | redacted in log |

---

## 14. Results, Limitations, Improvements
- **Results:** complete, tamper-evident, replayable, explainable record of agent behavior.
- **Limitations:** storage cost; rationale quality depends on the agent; redaction vs usefulness trade-off.
- **Improvements:** cryptographic signing; distributed-trace integration (#48); automated anomaly detection over logs.

---

## 15. Conclusion & References
An audit/explainability layer makes agents accountable: every decision logged with rationale, in a
tamper-evident, replayable record — the foundation of trust and compliance. **References:**
audit logging, hash-chained/Merkle logs, explainable AI, OpenTelemetry; sibling **#05** (state machine),
**#39/#42** (HITL/policy), **#48** (observability).
