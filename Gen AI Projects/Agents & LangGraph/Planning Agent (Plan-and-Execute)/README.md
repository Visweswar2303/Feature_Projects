# Planning Agent (Plan-and-Execute)

> **Category:** Agents & LangGraph · **Project #31** · slug `ag-plan-execute`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** An agent that **plans** a multi-step solution, **executes** steps, and **replans** on failure (plan-and-execute; Plan-and-Solve prompting, Wang et al., 2023).
**Problem:** reactive step-by-step agents lose the plot on long tasks; planning upfront improves coherence and lets execution be checked against the plan. **Objectives:** coherent multi-step execution, replanning, bounded budgets.
**Use cases:** complex task automation, multi-tool workflows, research with structure.

## 2. Requirements
**Functional:** generate plan (ordered steps); execute each (tools/LLM); verify step result; replan on failure; finalize. **Non-functional:** plan validation, step budget, destructive-action confirmation.

## 3. Architecture (LangGraph)
```mermaid
flowchart TD
    Q[Goal] --> PLAN[Planner → steps]
    PLAN --> EXE[Execute next step]
    EXE --> CHK{Step ok?}
    CHK -->|yes| MORE{More steps?}
    CHK -->|no| REPLAN[Replan]
    REPLAN --> EXE
    MORE -->|yes| EXE
    MORE -->|no| FIN[Finalize]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Planner | decompose goal into ordered steps |
| Executor | run a step (tool/LLM/retrieval) |
| Verifier | check step output vs expected |
| Replanner | revise plan on failure/new info |
| Governor | step/replan budgets |

## 5. Tech Stack
LangGraph · planner + executor LLM · tools (incl. retrieval) · verifier.

## 6. Data & Schema
```mermaid
erDiagram
    TASK ||--o{ PLAN_STEP : has
    TASK { uuid id PK; text goal; string status; int replans }
    PLAN_STEP { uuid id PK; uuid task_id FK; int order; text description; string status; jsonb result }
```

## 7. API
`POST /solve {goal}` → `{result, plan[], steps[], replans}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval is **an executable step type** — the planner can include "retrieve X" steps; results feed later steps. Also used to **retrieve SOPs/procedures** that inform the plan.
| Technique | Role |
|-----------|------|
| Retrieval-as-step | gather info mid-plan |
| Procedure retrieval | fetch relevant how-to/SOP to shape the plan |
### 8.2 Shape (a step)
```jsonc
{ "order":2,"description":"retrieve latest revenue","status":"done",
  "result":[{"chunk_id":"c1","content":"..."}] }
```
### 8.3 Ablation
plan-execute vs reactive ReAct; replanning on/off; retrieval-step effect.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Goal] --> G1[Plan validation - feasible, no dangerous ops without approval]
    G1 --> EXE[Execute]
    EXE --> G2[Per-step verification]
    G2 --> G3[Destructive-action confirmation]
    G3 --> G4[Step/replan budget]
    G4 --> FIN[Finalize]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Plan validation | check plan feasibility + flag dangerous steps |
| Step verification | validate each step's output before proceeding |
| Destructive-action confirmation | writes/sends/deletes require approval (ties to #32) |
| Step/replan budget | bound total work; prevent runaway |

**Failure handling:** repeated step failure → replan (bounded); unfeasible plan → refuse/ask for clarification.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant P as Planner
    participant E as Executor
    U->>P: solve(goal)
    P-->>E: plan steps
    loop steps
      E->>E: execute + verify
      alt fail
        E->>P: replan
        P-->>E: new steps
      end
    end
    E-->>U: result + plan + steps
```

## 10b. Backend Design
LangGraph: planner node → executor loop with verifier → replanner. Budgets enforced; destructive steps gated; plan + steps persisted.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Plan view | ordered steps with status |
| Execution log | per-step results |
| Replan indicator | when/why plan changed |
| Approval modal | for destructive steps |

State: Planning→Executing→(Replanning)→Done.

## 11–12. Install/Deploy
Env: `PLANNER_MODEL`, `MAX_STEPS`, `MAX_REPLANS`, `DANGEROUS_ACTIONS`. LangGraph runtime.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | multi-step goal | coherent plan + execution |
| T2 | step fails | replans and recovers |
| T3 | destructive step | confirmation required |
| T4 | plan-execute vs reactive | better on long tasks |
| T5 | retrieval step | info gathered + used |
| T6 | runaway | budget stops |

## 14. Results, Limitations, Improvements
**Results:** planning improves long-task coherence vs reactive agents. **Limitations:** planner errors cascade; replan cost; verification difficulty. **Improvements:** reflection, HITL approval (#32), multi-agent decomposition (#35/#38).

## 15. Conclusion & References
Plan-and-execute agent with plan validation, verification, and action-gating guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: HITL #32; ReAct #27; multi-agent #35/#38.
