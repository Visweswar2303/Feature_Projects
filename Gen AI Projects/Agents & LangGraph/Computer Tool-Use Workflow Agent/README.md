# Computer Tool-Use Workflow Agent

> **Category:** Agents & LangGraph · **Project #34** · slug `ag-workflow`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** An agent that **orchestrates a real multi-tool business workflow end-to-end** (e.g. intake → enrich → decide → act → notify), coordinating multiple systems with idempotency and rollback.
**Problem:** real workflows span many tools/APIs with side effects; naive agents produce partial/duplicate/irreversible states. **Objectives:** reliable end-to-end execution with idempotency, rollback, and confirmation on side effects.
**Use cases:** ops automation, ticket resolution, onboarding, order processing.

## 2. Requirements
**Functional:** define a workflow (steps + tools); execute with state; handle retries/compensation (rollback); confirm side-effecting steps; report. **Non-functional:** idempotent steps, durable state, audit, exactly-once effects.

## 3. Architecture (LangGraph)
```mermaid
flowchart TD
    START([Trigger]) --> INTAKE[Intake step]
    INTAKE --> ENRICH[Enrich via retrieval/tools]
    ENRICH --> DECIDE[Decide]
    DECIDE --> ACT{Side effect?}
    ACT -->|yes| CONF[Confirm + execute idempotently]
    ACT -->|no| NEXT[Next]
    CONF --> COMP{Failure?}
    COMP -->|yes| ROLL[Compensate/rollback]
    COMP -->|no| NOTIFY[Notify]
    NEXT --> NOTIFY
    NOTIFY --> END([Done])
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Workflow definition | steps, tools, transitions |
| Executor | run steps with durable state |
| Idempotency manager | dedupe effects via keys |
| Compensator | rollback/compensation on failure (saga pattern) |
| Confirmation gate | approve side-effecting steps |
| Reporter/auditor | outcome + audit trail |

## 5. Tech Stack
LangGraph (durable state, checkpointing) · tool/API integrations · idempotency store · audit store.

## 6. Data & Schema
```mermaid
erDiagram
    WORKFLOW_RUN ||--o{ STEP_EXEC : has
    WORKFLOW_RUN { uuid id PK; string workflow; string status; jsonb context }
    STEP_EXEC { uuid id PK; uuid run_id FK; string step; string status; string idempotency_key; jsonb result; bool compensated }
```

## 7. API
`POST /workflows/{name}/run {input}` → `{run_id, status}` · `POST /resume {run_id}` · `GET /runs/{run_id}` (status + steps).

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval provides **procedures/SOPs and enrichment data** that drive workflow decisions — e.g. retrieve the handling policy for a ticket type, or customer context to enrich a case.
| Technique | Role |
|-----------|------|
| SOP/procedure retrieval | fetch the correct process for the case |
| Enrichment retrieval | pull related records/context for decisions |
### 8.2 Shape (enrichment)
```jsonc
{ "step":"enrich","retrieved":[{"sop":"Refund >$100 needs manager approval","source":"ops.pdf"}] }
```
### 8.3 Ablation
SOP-retrieval on/off (decision correctness); enrichment effect on outcomes.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    S[Step] --> G1[Idempotency guard - key per effect]
    G1 --> G2[Side-effect confirmation]
    G2 --> EXEC[Execute]
    EXEC --> G3{Failure?}
    G3 -->|yes| G4[Compensation/rollback - saga]
    G3 -->|no| G5[Audit log]
    G4 --> G5
```
| Guardrail | Mechanism |
|-----------|-----------|
| Idempotency | effect keyed by idempotency key; replays are no-ops (exactly-once) |
| Side-effect confirmation | risky external actions gated (ties to #32) |
| Compensation/rollback | saga pattern undoes prior steps on failure |
| Durable state | resumable, no lost/duplicated work |
| Injection defense | external data (incl. retrieved SOPs) treated as untrusted |

**Failure handling:** step failure → compensate completed steps → safe terminal state; partial effect → idempotency prevents duplicates on retry.

## 10. Workflow
```mermaid
sequenceDiagram
    participant Tr as Trigger
    participant W as Workflow Agent
    participant Tool as External tools
    Tr->>W: run(input)
    W->>W: intake → enrich (retrieve SOP/context)
    W->>Tool: side-effecting action (idempotent, confirmed)
    alt failure
      W->>Tool: compensate prior steps
    end
    W->>W: notify + audit
    W-->>Tr: result
```

## 10b. Backend Design
LangGraph durable workflow runtime; idempotency store (keys); saga compensations; confirmation gates for side effects; full audit. Each external integration isolated.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Workflow run view | steps, status, current position |
| Step detail | inputs/outputs, retrieved SOP/context |
| Confirmation panel | approve side-effecting steps |
| Audit/compensation log | what ran, what rolled back |

State: Triggered→Running→(Confirm/Compensate)→Done.

## 11–12. Install/Deploy
Env: `STATE_STORE_URL`, `IDEMPOTENCY_STORE_URL`, `SOP_RETRIEVER_URL`, integration creds. Durable runtime; audit retention.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | full workflow happy path | completes end-to-end |
| T2 | retry same request | idempotent; no duplicate effects |
| T3 | mid-workflow failure | compensations roll back prior steps |
| T4 | side-effecting step | confirmation required |
| T5 | SOP retrieval | correct process chosen |
| T6 | crash | resume from durable state |

## 14. Results, Limitations, Improvements
**Results:** reliable multi-tool workflows with exactly-once effects and rollback. **Limitations:** compensation design complexity; integration brittleness; confirmation latency. **Improvements:** richer saga patterns, multi-agent decomposition (#35/#38), learned routing, observability dashboards.

## 15. Conclusion & References
End-to-end workflow agent with idempotency, compensation, and confirmation guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: HITL #32; plan-execute #31; LangGraph #28; multi-agent #35/#38.
