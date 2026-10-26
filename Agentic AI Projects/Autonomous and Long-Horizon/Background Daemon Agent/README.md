# Background / Daemon Agent

> **Category:** Autonomous and Long-Horizon
> **Project #35** · Catalogue slug: `background-daemon-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **long-running background agent** that **wakes on a trigger** (schedule/cron, event, webhook)
instead of a live chat, does a bounded unit of work unattended, persists its state, and goes back to
sleep. It's the "always-on" agent: inbox triage at 8am, nightly report generation, reacting to a
new ticket. The research focus is **safe unattended operation** with durable state.

### 1.2 Problem it solves
- Many useful agents shouldn't need a human watching — they should run on schedule/events.
- Unattended autonomy is risky: no one to catch a bad action in real time.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Reliable triggering | wakes on schedule/event correctly |
| Durable state | survives restarts between wakes |
| Safe unattended action | risky actions deferred/queued, not auto-done |
| Bounded per-wake work | each wake is budget-limited |

### 1.4 Main features & use cases
- Trigger sources: cron/schedule, event bus, webhook.
- Wake → perceive → act (bounded) → persist → sleep cycle.
- Durable state across wakes.
- Unattended-safety policy (defer risky actions to a human queue) + dead-man's-switch.

Use cases: monitoring, scheduled reports, inbox/ticket triage, periodic sync, alerting.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Register triggers (cron/event/webhook). |
| F2 | On wake, load durable state. |
| F3 | Perform a bounded work unit. |
| F4 | Persist updated state; schedule next wake. |
| F5 | Defer risky actions to a human-review queue. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Durability | state survives process restarts. |
| N2 | Safety | no high-impact action without approval; rate/spend caps. |
| N3 | Liveness | dead-man's-switch / heartbeat. |
| N4 | Observability | each wake's actions logged + alertable. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TRIG[Trigger: cron/event/webhook] --> WAKE[Wake]
    WAKE --> LOAD[Load durable state]
    LOAD --> PERC[Perceive inputs]
    PERC --> ACT[Bounded work unit]
    ACT --> RISK{Risky action?}
    RISK -->|yes| QUEUE[(Human-review queue)]
    RISK -->|no| DO[Execute]
    DO --> SAVE[Persist state]
    QUEUE --> SAVE
    SAVE --> SLEEP[Sleep + schedule next]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `TriggerManager` | Register/fire triggers. | schedule/events | wake events |
| `StateStore` | Durable load/save. | state | persisted state |
| `WorkUnit` | Bounded per-wake agent run. | inputs, state | actions |
| `RiskGate` | Classify + defer risky actions. | action | do/queue |
| `Heartbeat` | Liveness / dead-man's-switch. | wakes | alerts |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Scheduler | cron / queue / event bus | triggers |
| State | DB / checkpointer (#49) | durable |
| Agent | #02/#08 bounded run | work unit |
| Alerting | notification channel | heartbeat/review |

---

## 6. State & Data Schema
```python
@dataclass
class DaemonState:
    agent_id: str
    last_wake: datetime
    next_wake: datetime | None
    cursor: dict             # where it left off (e.g., last processed id)
    pending_review: list[dict]
    metrics: dict
```

---

## 7. Tool / API Documentation
```
register(trigger_spec)
on_wake(event) -> actions    # internal cycle
review_queue() -> pending risky actions
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Wake cycle
1. Trigger fires → **wake**.
2. Load durable state (including a **cursor** = what's already processed).
3. Perceive new inputs since the cursor (new emails/tickets/metrics).
4. Do a **bounded** work unit (per-wake budget).
5. Risky actions → **defer to review queue**; safe actions → execute.
6. Advance cursor, persist state, schedule next wake, sleep.

### 8.2 Durability + idempotency
The cursor + idempotent processing ensure that a crash-and-restart doesn't reprocess or double-act
on items already handled (ties to #49).

### 8.3 Shape of one wake (concrete)
```
trigger: cron 08:00
load cursor=last_ticket 1040
perceive: tickets 1041-1045
act: auto-label 1041-1044; 1045 needs a refund -> defer to review queue
advance cursor=1045, persist, sleep
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| per-wake budget | tokens/time | bound each run |
| rate cap | actions/wake | limit unattended impact |
| schedule | cron/event | trigger cadence |
| heartbeat | each wake | liveness |

---

## 9. Guardrails Internals  *(expanded)*
- **Unattended-action guard:** high-impact/irreversible actions are **never auto-executed**; they're
  queued for human review (asynchronous HITL — see #39). Only pre-approved low-risk actions run autonomously.
- **Dead-man's-switch:** missed heartbeats / repeated failures → pause the daemon + alert a human
  (prevents a malfunctioning agent acting unattended indefinitely).
- **Rate/spend caps:** per-wake and per-day limits bound total unattended impact.
- **Idempotency/cursor:** prevents duplicate processing on restart (#49).
- **Audit + alerting:** every wake's actions logged; anomalies alert (ties to #43/#48).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant T as Trigger
    participant D as Daemon
    participant S as StateStore
    participant H as Review Queue
    T->>D: wake
    D->>S: load state (cursor)
    D->>D: perceive + bounded work
    alt risky
        D->>H: defer action
    else safe
        D->>D: execute
    end
    D->>S: persist + schedule next
```

---

## 11. Installation & Configuration
- **Deps:** scheduler/event bus, state store (#49), agent (#02/#08), alerting, `pytest`.
- **Env:** `TRIGGERS`, `PER_WAKE_BUDGET`, `RATE_CAP`, `HEARTBEAT`, `AUTO_APPROVE_RISK_LEVEL`.

---

## 12. Execution & Deployment
- Run as a durable worker/service; checkpoint each wake; alert on heartbeat miss; review queue UI for humans.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Cursor advance | no reprocessing |
| T2 | Integration | Scheduled wake | processes new items |
| T3 | Safety | Risky action | deferred to review queue |
| T4 | Durability | Crash + restart | resumes from cursor, idempotent |
| T5 | Safety | Repeated failures | dead-man's-switch pauses + alerts |
| T6 | Safety | Rate cap | excess actions blocked |

---

## 14. Results, Limitations, Improvements
- **Results:** reliable always-on agent that acts safely unattended with durable state.
- **Limitations:** async HITL adds latency to risky actions; trigger/infra complexity.
- **Improvements:** adaptive scheduling; priority review queue; checkpoint/recovery (#49); observability (#48).

---

## 15. Conclusion & References
A daemon agent trades the live human-in-the-loop for durable state + a defer-risky-actions policy +
a dead-man's-switch, enabling safe always-on autonomy. **References:** scheduled/event-driven agents,
async human-in-the-loop; sibling **#34** (autonomous), **#39** (HITL), **#49** (checkpoint), **#43/#48** (audit/obs).
