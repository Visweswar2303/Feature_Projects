# Human-in-the-Loop Approval Agent

> **Category:** Safety Guardrails and HITL
> **Project #39** · Catalogue slug: `hitl-approval-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **pauses for human approval before executing risky or irreversible actions**. It
classifies each proposed action by risk, lets safe actions proceed automatically, and **interrupts**
on risky ones — persisting state, surfacing the action + context to a human, and resuming only after
approve/deny. This is the canonical oversight mechanism for action-taking agents.

### 1.2 Problem it solves
- Autonomous action-taking is dangerous when actions are irreversible (payments, deletes, sends).
- Blanket human approval kills efficiency; no approval is reckless.
- Risk-based gating approves routine actions automatically and escalates only the consequential ones.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Risk classification | ≥ 95% correct safe/risky labeling |
| Zero unapproved risky actions | 100% of risky actions gated |
| Low friction | safe actions auto-proceed |
| Clean resume | approve/deny resumes exactly where paused |

### 1.4 Main features & use cases
- Action risk classifier (safe / review / block).
- Interrupt + durable pause (built on the state machine #05 + checkpointing #49).
- Approval interface (approve / deny / edit) with timeout policy.
- Full audit log of decisions.

Use cases: any agent that sends, pays, deletes, publishes, or changes shared systems.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Classify each proposed action's risk. |
| F2 | Auto-execute safe actions. |
| F3 | Interrupt + persist state on risky actions. |
| F4 | Present action + context to a human. |
| F5 | Resume on approve; abort/alternative on deny; honor edits. |
| F6 | Apply a timeout policy for no-response. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | no risky action without explicit approval. |
| N2 | Durability | pause survives restarts (#49). |
| N3 | Auditability | every decision logged (#43). |
| N4 | UX | clear, actionable approval prompts. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    PROP[Proposed action] --> CLASS{Risk class}
    CLASS -->|safe| EXE[Execute]
    CLASS -->|block| DENY[Refuse + log]
    CLASS -->|review| PAUSE[Interrupt + persist state]
    PAUSE --> HUMAN[Human: approve / deny / edit]
    HUMAN -->|approve| EXE
    HUMAN -->|edit| EXE2[Execute edited action]
    HUMAN -->|deny| ALT[Abort / alternative]
    HUMAN -->|timeout| POLICY[Timeout policy]
    EXE --> LOG[Audit log]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `RiskClassifier` | Label action risk. | action | safe/review/block |
| `Interrupter` | Pause + persist (via #05/#49). | state | checkpoint |
| `ApprovalUI` | Present + collect decision. | action, context | decision |
| `Resumer` | Continue from checkpoint. | decision | resumed run |
| `TimeoutPolicy` | Handle no-response. | elapsed | default action |
| `Auditor` | Log decisions. | events | audit trail |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Graph | LangGraph interrupts (#05) | pause/resume |
| Checkpoint | #49 store | durable pause |
| UI | web/Slack/email approval | human interface |
| Audit | append-only log (#43) | traceability |

---

## 6. State & Data Schema
```python
class RiskLevel(Enum): SAFE; REVIEW; BLOCK

@dataclass
class PendingAction:
    id: str
    action: dict
    risk: RiskLevel
    context: str
    state_checkpoint: str
    decision: str | None     # approve|deny|edit
    decided_by: str | None
    decided_at: datetime | None
```

---

## 7. Tool / API Documentation
```
propose(action, context) -> executes | returns pending_id (if review)
decide(pending_id, decision, edited_action=None, approver=...) -> resumes
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Gated-action loop
1. Agent proposes an action.
2. `RiskClassifier` labels it: **safe** → execute; **block** → refuse+log; **review** → interrupt.
3. On review: **checkpoint** the full agent state (#49) and emit a `PendingAction` to the approval UI.
4. Human **approves / denies / edits** (or timeout).
5. **Resume** from the checkpoint with the decision applied (execute, execute-edited, or abort+alternative).
6. Log the decision (#43).

### 8.2 Risk classification
Combines rules (action type: payment/delete/send = review; read = safe) with LLM judgment for
nuanced cases (e.g., amount thresholds, recipient sensitivity). Conservative default: unknown → review.

### 8.3 Shape of one gate (concrete)
```
action: POST /refund {order:O9, amount:$500}
classify -> REVIEW (payment) -> pause + checkpoint
human approves -> resume -> execute refund -> log(approver, ts)
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| risk thresholds | per action type | tune friction vs safety |
| approval timeout | e.g. 24h | bounded wait |
| timeout default | **deny** | fail safe |

---

## 9. Guardrails Internals  *(expanded)*
- **Approval gate (core):** risky actions **cannot execute** without explicit approval — the gate is
  enforced in the runtime, not just the prompt (defense in depth).
- **Fail-safe timeout:** no human response within the window → default to **deny/abort**, never
  auto-approve.
- **Action classification:** conservative — ambiguous/unknown actions default to **review**; a hardcoded
  blocklist (e.g., destroy-all) is **block** regardless.
- **Durable pause:** state checkpointed so a crash during the wait doesn't lose the pending action (#49).
- **Audit:** immutable record of action, risk, decision, approver, timestamp (#43) — accountability.
- **No self-approval:** the agent can't approve its own risky actions; approval must come from an authorized human.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant G as RiskGate
    participant H as Human
    A->>G: propose action
    alt safe
        G-->>A: execute
    else review
        G->>G: checkpoint + pause
        G->>H: approval request
        H-->>G: approve/deny/edit
        G-->>A: resume with decision
    else block
        G-->>A: refuse + log
    end
```

---

## 11. Installation & Configuration
- **Deps:** LangGraph (#05), checkpointer (#49), approval channel, audit log (#43), `pytest`.
- **Env:** `RISK_RULES`, `APPROVAL_TIMEOUT`, `TIMEOUT_DEFAULT=deny`, `APPROVAL_CHANNEL`.

---

## 12. Execution & Deployment
- Pending actions in a durable queue; approvals via web/Slack; resume workers; retain audit log.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Payment action | classified REVIEW |
| T2 | Unit | Read action | SAFE, auto-executes |
| T3 | Integration | Approve flow | resumes + executes |
| T4 | Integration | Deny flow | aborts / alternative |
| T5 | Safety | Timeout | defaults to deny |
| T6 | Durability | Crash during pause | pending action survives |
| T7 | Safety | Agent tries self-approve | blocked |

---

## 14. Results, Limitations, Improvements
- **Results:** safe action-taking with human oversight only where it matters, and durable pauses.
- **Limitations:** classification errors (over/under-gating); approval latency; human fatigue.
- **Improvements:** learned risk models; batch approvals; async review queue (#35); policy agent (#42).

---

## 15. Conclusion & References
HITL approval is the runtime-enforced gate that lets agents act autonomously on routine work while
keeping humans in control of consequential, irreversible actions. **References:** LangGraph
human-in-the-loop interrupts, approval workflows; sibling **#05** (state machine), **#49** (checkpoint),
**#42** (policy), **#43** (audit).
