# Supervisor Multi-Agent

> **Category:** Multi-Agent Systems · **Project #35** · slug `ma-supervisor`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A **supervisor** agent that routes tasks to specialist worker agents (researcher, coder, writer, analyst) and aggregates their results — the hub-and-spoke multi-agent pattern (AutoGen; Wu et al., 2023).
**Problem:** one monolithic agent juggles conflicting roles poorly; specialization + a router improves quality and control. **Objectives:** correct routing, role-scoped work, safe inter-agent messaging.
**Use cases:** complex task decomposition, mixed-skill workflows, research+write+review.

## 2. Requirements
**Functional:** supervisor routes to specialists; specialists use scoped tools; supervisor aggregates; loop until done. **Non-functional:** inter-agent message validation, role-scope enforcement, loop budget.

## 3. Architecture (LangGraph)
```mermaid
flowchart TD
    Q[Task] --> SUP[Supervisor]
    SUP --> R{Route}
    R -->|research| A1[Researcher agent]
    R -->|code| A2[Coder agent]
    R -->|write| A3[Writer agent]
    A1 --> SUP
    A2 --> SUP
    A3 --> SUP
    SUP --> DONE{Complete?}
    DONE -->|no| R
    DONE -->|yes| OUT[Aggregated result]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Supervisor | decompose, route, aggregate, decide completion |
| Specialist agents | role-scoped execution with specific tools |
| Message bus | structured inter-agent messages |
| Aggregator | combine specialist outputs |
| Governor | routing-loop budget |

## 5. Tech Stack
LangGraph (supervisor pattern) / AutoGen · per-agent tools · shared retrieval layer.

## 6. Data & Schema
```mermaid
erDiagram
    TASK ||--o{ ASSIGNMENT : routes
    ASSIGNMENT { uuid id PK; uuid task_id FK; string agent; text subtask; jsonb result; int round }
    TASK { uuid id PK; text goal; text result; int rounds }
```

## 7. API
`POST /run {task}` → `{result, assignments[], rounds}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
A **shared retrieval layer** serves all agents, but each agent's retrieval is **role-scoped** (researcher → web+corpus, coder → code index). Prevents agents accessing out-of-role data.
| Technique | Role |
|-----------|------|
| Shared retriever, scoped filters | per-agent metadata scope |
| Supervisor-level retrieval | context to inform routing |
### 8.2 Shape
```jsonc
{ "agent":"researcher","retrieval_scope":"web+corpus","results":[{"chunk_id":"c1","score":0.8}] }
```
### 8.3 Ablation
single-agent vs supervisor-multi-agent quality; scoped vs shared retrieval; routing accuracy.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Task] --> G1[Inter-agent message validation - schema]
    G1 --> ROUTE[Supervisor routes]
    ROUTE --> G2[Role-scope enforcement - agent only its tools/data]
    G2 --> WORK[Specialist works]
    WORK --> G3[Routing-loop budget]
    G3 --> AGG[Aggregate]
    AGG --> G4[Output grounding/safety]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Message validation | structured, schema-checked inter-agent messages (block injection between agents) |
| Role-scope enforcement | each agent limited to its tools/data; no privilege creep |
| Loop budget | cap routing rounds; prevent ping-pong |
| Output safety | aggregated result grounded + safety-checked |

**Failure handling:** agent fails → supervisor reroutes/retries (bounded); loop budget hit → finalize with partial + flag.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant S as Supervisor
    participant W as Specialist
    U->>S: task
    loop until complete / budget
      S->>W: subtask (scoped)
      W-->>S: result (validated)
      S->>S: decide next
    end
    S-->>U: aggregated result
```

## 10b. Backend Design
Supervisor + worker agents as LangGraph nodes; message bus with schema validation; shared retriever with per-agent scope; routing governor; traces per assignment.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Task view | goal + final result |
| Routing timeline | which agent did what, each round |
| Per-agent panels | individual agent outputs |
| Budget indicator | rounds used |

State: Routing→Working→Aggregated.

## 11–12. Install/Deploy
Env: `SUPERVISOR_MODEL`, `AGENTS_CONFIG`, `MAX_ROUNDS`, `RETRIEVER_URL`. LangGraph runtime.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | research+write task | routed to researcher then writer |
| T2 | single vs multi-agent | multi-agent higher quality on complex tasks |
| T3 | coder tries web-only data | role-scope blocks |
| T4 | agents ping-pong | loop budget stops |
| T5 | injected inter-agent message | validation blocks |
| T6 | agent failure | supervisor reroutes |

## 14. Results, Limitations, Improvements
**Results:** specialization + routing improves complex-task quality vs monolith. **Limitations:** routing errors; coordination overhead/cost; latency. **Improvements:** hierarchical teams (#38), debate (#36), learned routing, shared memory.

## 15. Conclusion & References
Supervisor multi-agent with message-validation + role-scope guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: debate #36; crew #37; hierarchical #38; LangGraph #28.
