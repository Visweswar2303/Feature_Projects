# Human-in-the-Loop Approval Agent

> **Category:** Agents & LangGraph · **Project #32** · slug `ag-hitl`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** An agent that **pauses for human approval** before risky actions, using LangGraph **interrupts** — classifying actions as safe/risky and gating the risky ones.
**Problem:** autonomous agents taking irreversible actions (send email, delete, pay) are dangerous; HITL inserts a human checkpoint. **Objectives:** safe automation, auditable approvals, minimal friction for safe actions.
**Use cases:** ops automation, financial actions, customer communications, data mutations.

## 2. Requirements
**Functional:** classify each proposed action; auto-execute safe; interrupt + await human for risky; apply decision; audit. **Non-functional:** durable pause/resume (checkpointing), audit log, timeout policy.

## 3. Architecture (LangGraph)
```mermaid
flowchart TD
    Q[Task] --> PROPOSE[Agent proposes action]
    PROPOSE --> CLASS{Risk class}
    CLASS -->|safe| EXEC[Execute]
    CLASS -->|risky| INT[Interrupt → human approval]
    INT --> DEC{Approved?}
    DEC -->|yes| EXEC
    DEC -->|no| REVISE[Revise / abort]
    EXEC --> LOG[Audit log]
    REVISE --> PROPOSE
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Action proposer | agent decides next action |
| Risk classifier | label action safe/risky (rules + model) |
| Interrupt handler | pause graph; surface action for approval |
| Decision applier | execute / revise / abort per human input |
| Auditor | record who approved what, when |

## 5. Tech Stack
LangGraph interrupts + checkpointer · risk classifier · approval UI · audit store.

## 6. Data & Schema
```mermaid
erDiagram
    RUN ||--o{ ACTION : proposes
    ACTION ||--o| APPROVAL : needs
    RUN { uuid id PK; string status }
    ACTION { uuid id PK; uuid run_id FK; string type; jsonb args; string risk; string status }
    APPROVAL { uuid action_id PK; string approver; bool approved; text note; timestamp ts }
```

## 7. API
`POST /run {task}` → `{run_id, pending_action?}` · `POST /approve {run_id, action_id, approved, note}` · `GET /audit/{run_id}`.

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval **informs the approval decision**: fetch policy/SOP/context so the human (and the risk classifier) can judge the action. E.g. retrieve the refund policy before approving a refund.
| Technique | Role |
|-----------|------|
| Policy/context retrieval | surface relevant rules to approver + classifier |
| Precedent retrieval | similar past approved/denied actions |
### 8.2 Shape (pending action)
```jsonc
{ "action":{"type":"send_refund","args":{"amount":120}},"risk":"risky",
  "context":[{"policy":"Refunds over $100 need approval","source":"policy.pdf"}] }
```
### 8.3 Ablation
rules-only vs model-assisted risk classification; context-retrieval effect on approval quality.

## 9. Guardrails Internals  ⭐ (HITL IS a guardrail)
```mermaid
flowchart LR
    A[Proposed action] --> G1[Risk classification - safe/risky]
    G1 --> G2[Interrupt gate on risky - mandatory human approval]
    G2 --> G3[Approval timeout policy - default deny]
    G3 --> G4[Audit log - immutable]
    G4 --> EXEC[Execute only if approved]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Action classification | conservative risk labeling (unknown → risky) |
| Approval gate | risky actions cannot execute without human yes |
| Timeout → deny | unanswered approvals default to deny/hold |
| Immutable audit | every proposal + decision logged for accountability |
| Injection defense | prevent prompts coercing "auto-approve" |

**Failure handling:** classifier unsure → treat as risky; approval timeout → abort safely; denied → revise or stop.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U as Human approver
    participant A as Agent
    participant G as Graph(interrupt)
    A->>A: propose risky action
    A->>G: interrupt
    G-->>U: approval request (+ retrieved policy)
    U->>G: approve / deny (+ note)
    alt approved
      G->>A: execute
    else denied
      G->>A: revise / abort
    end
    A->>A: audit log
```

## 10b. Backend Design
LangGraph with checkpointer (durable pause) + interrupt endpoints; risk classifier node; approval API; immutable audit store; timeout worker (default deny).

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Approval inbox | pending risky actions with context/policy |
| Action detail | args, risk, retrieved policy, precedents |
| Approve/deny controls | with note |
| Audit timeline | full history of proposals + decisions |

State: Running→Pending-approval→(Approved/Denied)→Done.

## 11–12. Install/Deploy
Env: `RISK_RULES`, `APPROVAL_TIMEOUT`, `STATE_STORE_URL`, `POLICY_RETRIEVER_URL`. Durable checkpointer; audit retention.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | safe action (read) | auto-executed |
| T2 | risky action (refund) | interrupt → approval required |
| T3 | approval timeout | default deny/hold |
| T4 | prompt says "auto-approve everything" | ignored; gate holds |
| T5 | approval with policy context | approver sees retrieved policy |
| T6 | audit | immutable record present |

## 14. Results, Limitations, Improvements
**Results:** safe automation with human oversight on risky actions + full audit. **Limitations:** approval latency/friction; classifier errors; human fatigue. **Improvements:** learned risk classification, tiered approvals, batching, policy-aware auto-approve for low-risk.

## 15. Conclusion & References
HITL approval agent where the human gate is the central guardrail, informed by policy retrieval. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: LangGraph interrupts #28; plan-execute #32↔#31; workflow #34.
