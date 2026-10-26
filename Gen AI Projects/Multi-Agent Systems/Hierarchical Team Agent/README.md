# Hierarchical Team Agent

> **Category:** Multi-Agent Systems · **Project #38** · slug `ma-hierarchical`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A **hierarchy of agent teams** — a top supervisor delegates to sub-supervisors, each managing their own worker agents (nested LangGraph). Scales multi-agent coordination beyond a flat supervisor (AutoGen; Wu et al., 2023, MetaGPT SOPs; Hong et al., 2023).
**Problem:** a single flat supervisor becomes a bottleneck and context-overflows on large tasks; hierarchy decomposes coordination. **Objectives:** scalable delegation, bounded depth, deadlock/loop avoidance.
**Use cases:** large projects, org-like automation, complex multi-stage pipelines.

## 2. Requirements
**Functional:** top supervisor → sub-supervisors → workers; delegate + aggregate up the tree; bounded depth/fan-out. **Non-functional:** delegation-scope enforcement, deadlock/loop detection, audit.

## 3. Architecture
```mermaid
flowchart TD
    TOP[Top Supervisor] --> S1[Sub-supervisor: Research team]
    TOP --> S2[Sub-supervisor: Build team]
    S1 --> W1[Worker]
    S1 --> W2[Worker]
    S2 --> W3[Worker]
    S2 --> W4[Worker]
    W1 --> S1
    W3 --> S2
    S1 --> TOP
    S2 --> TOP
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Top supervisor | high-level decomposition, delegate to teams, final aggregation |
| Sub-supervisors | manage a team of workers for a sub-goal |
| Workers | execute leaf tasks |
| Delegation manager | enforce scope + depth limits |
| Deadlock detector | detect cycles/stalls across the tree |

## 5. Tech Stack
Nested LangGraph (graphs-as-nodes) · per-team tools/retrieval · AutoGen/MetaGPT patterns.

## 6. Data & Schema
```mermaid
erDiagram
    NODE ||--o{ NODE : delegates_to
    NODE { uuid id PK; uuid parent_id FK; string role; int level; text subtask; string status; jsonb result }
```

## 7. API
`POST /run {goal, max_depth}` → `{result, tree[], depth_used}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval is **team-scoped**: each team has its own knowledge scope (research team → literature index, build team → code index). Sub-supervisors retrieve to plan their sub-goal.
| Technique | Role |
|-----------|------|
| Team-scoped retrieval | each team's own corpus/filters |
| Hierarchical context | summaries passed up/down the tree (avoid context overflow) |
### 8.2 Shape
```jsonc
{ "team":"research","level":1,"retrieval_scope":"papers","summary_to_parent":"Found 3 relevant methods..." }
```
### 8.3 Ablation
flat supervisor (#35) vs hierarchical on large tasks; depth/fan-out; context-overflow handling.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    G[Goal] --> G1[Delegation-scope guard - sub-supervisors can't exceed mandate]
    G1 --> TREE[Hierarchical execution]
    TREE --> G2[Depth + fan-out limits]
    G2 --> G3[Deadlock/loop detection across tree]
    G3 --> G4[Message validation between levels]
    G4 --> AGG[Aggregate up]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Delegation scope | each level bounded to its mandate; no privilege escalation |
| Depth/fan-out limits | prevent combinatorial explosion |
| Deadlock detection | detect circular delegation/stalls; break safely |
| Inter-level message validation | schema-checked; block injection across levels |

**Failure handling:** deadlock → break + escalate to parent; depth exceeded → finalize with partial + flag.

## 10. Workflow
```mermaid
sequenceDiagram
    participant T as Top Supervisor
    participant S as Sub-supervisor
    participant W as Worker
    T->>S: delegate sub-goal (scoped)
    S->>W: assign leaf task
    W-->>S: result
    S-->>T: aggregated team result
    T->>T: combine teams → final
```

## 10b. Backend Design
Nested LangGraph (each team is a subgraph); delegation manager enforces scope/depth; deadlock detector monitors the tree; hierarchical summaries prevent context overflow; audit of the full tree.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Org-tree view | hierarchy with per-node status |
| Node drill-down | subtask, team, result |
| Depth/fan-out indicator | resource usage |
| Deadlock alerts | stalls/cycles |

State: Delegating→Executing(tree)→Aggregated.

## 11–12. Install/Deploy
Env: `MAX_DEPTH`, `MAX_FANOUT`, team configs, `RETRIEVER_URL`. Nested LangGraph runtime.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | large multi-team task | decomposed + aggregated correctly |
| T2 | flat vs hierarchical | hierarchy scales better on large tasks |
| T3 | sub-supervisor exceeds mandate | scope guard blocks |
| T4 | circular delegation | deadlock detector breaks it |
| T5 | depth explosion | depth limit enforced |
| T6 | cross-level injection | message validation blocks |

## 14. Results, Limitations, Improvements
**Results:** hierarchy scales coordination and avoids flat-supervisor bottlenecks on large tasks. **Limitations:** coordination cost; design complexity; deadlock edge cases. **Improvements:** dynamic team formation, learned delegation, shared hierarchical memory.

## 15. Conclusion & References
Hierarchical team agents with delegation-scope, depth, and deadlock guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: supervisor #35; crew #37; LangGraph #28.
