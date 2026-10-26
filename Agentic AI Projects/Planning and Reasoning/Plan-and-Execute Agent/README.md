# Plan-and-Execute Agent

> **Category:** Planning and Reasoning
> **Project #08** · Catalogue slug: `plan-and-execute`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Separate **planning** from **execution**. Instead of deciding one step at a time (ReAct), the agent
first produces a **full multi-step plan**, then executes steps in order, and **replans** when a step
fails or reality diverges from the plan. This improves long-horizon coherence and makes the agent's
intent auditable before any action is taken.

### 1.2 Problem it solves
- Step-at-a-time agents lose the thread on long tasks and wander.
- A visible plan can be reviewed/approved before execution (safety).
- Replanning handles the gap between the plan and what actually happens.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Plan quality | ≥ 85% of plans executable without full re-plan |
| Replan correctness | recover from step failure ≥ 80% of the time |
| Step budget | bounded total steps; no runaway |
| Auditability | plan inspectable/approvable pre-execution |

### 1.4 Main features & use cases
- Planner node → ordered step list with dependencies.
- Executor node → runs one step (often a tool call or sub-agent).
- Replanner node → revises the remaining plan on failure/deviation.
- Optional pre-execution human approval of the plan (→ #39).

Use cases: multi-step workflows, research tasks, data pipelines, ops runbooks.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Generate an ordered plan with explicit steps + dependencies. |
| F2 | Execute steps sequentially (or by dependency order). |
| F3 | Capture each step's result into shared state. |
| F4 | Detect step failure or plan deviation. |
| F5 | Replan the remaining steps given results so far. |
| F6 | Stop when the goal is met or the step budget is exhausted. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Coherence | Plan keeps long tasks on track. |
| N2 | Safety | Destructive steps gated by confirmation. |
| N3 | Bounded | Step + replan budgets. |
| N4 | Observability | Plan + per-step results traced. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    G[Goal] --> PLAN[Planner -> step list]
    PLAN --> APPR{Approve plan? optional}
    APPR -->|no| PLAN
    APPR -->|yes| EXEC[Execute next step]
    EXEC --> OBS[Record result]
    OBS --> CHK{Goal met?}
    CHK -->|yes| DONE[Final answer]
    CHK -->|no| DEV{Step failed / deviated?}
    DEV -->|yes| REPLAN[Replanner -> revise remaining]
    REPLAN --> EXEC
    DEV -->|no| BUD{Budget left?}
    BUD -->|yes| EXEC
    BUD -->|no| STOP[Partial result]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Planner` | Produce ordered plan + deps. | goal, context | plan |
| `Executor` | Run one step (tool/sub-agent). | step, state | result |
| `Replanner` | Revise remaining steps. | plan, results, failure | new plan tail |
| `GoalChecker` | Decide if goal met. | state | done? |
| `PlanStore` | Persist plan + progress. | plan | checkpoint |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Graph | LangGraph (#05) | planner/executor/replanner nodes |
| LLM | strong model for planning | planning benefits from capability |
| Tools | #02 function calling | step execution |
| Store | checkpointer | plan + progress |

---

## 6. State & Data Schema
```python
@dataclass
class PlanStep:
    id: int
    description: str
    depends_on: list[int]
    tool: str | None
    status: str          # pending|running|done|failed
    result: Any

@dataclass
class PlanState:
    goal: str
    plan: list[PlanStep]
    cursor: int
    replans: int
    done: bool
    answer: str | None
```

---

## 7. Tool / API Documentation
```
run(goal: str, max_steps=20, max_replans=3, approve=False) -> {answer, plan, trace}
```
Executor invokes registered tools (#02 contracts) or sub-agents per step.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
1. **Plan:** model emits ordered steps with dependencies.
2. (Optional) **Approve:** human/policy reviews plan before any action.
3. **Execute:** run the next ready step (deps satisfied).
4. **Observe:** record result; `GoalChecker` tests completion.
5. **Replan** on failure/deviation: feed results + failure back to the planner for the *remaining*
   steps only (keep completed work).
6. Loop until done or step/replan budget exhausted.

### 8.2 Plan representation
A DAG of steps (dependencies allow parallelizable branches). Completed steps are immutable; replans
only rewrite the unexecuted tail.

### 8.3 Shape of one run (concrete)
```
goal: "Produce a competitor price comparison."
plan: [1 search competitors, 2 fetch prices (dep 1), 3 normalize, 4 tabulate, 5 summarize]
exec 1 ok, exec 2 fails (site down) -> replan 2' use cached source -> continue -> done
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_steps` | 20 | long-horizon but bounded |
| `max_replans` | 3 | avoid plan thrashing |
| planner `temperature` | 0.2–0.5 | some creativity in planning |
| executor `temperature` | 0.0 | reliable execution |

---

## 9. Guardrails Internals  *(expanded)*
- **Plan validation:** reject plans with cycles, undefined tools, or missing dependencies before execution.
- **Destructive-step confirmation:** steps classified destructive require approval (→ #39).
- **Step budget / replan cap:** prevent runaway or oscillating replans.
- **Goal-drift guard:** `GoalChecker` prevents "done" on an unmet goal and stops scope creep.
- **Failure handling:** step failure → replan tail (not full restart); unrecoverable → partial result.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant P as Planner
    participant E as Executor
    participant R as Replanner
    U->>P: goal
    P-->>U: plan (optional approval)
    loop steps
        E->>E: run step
        alt failure/deviation
            E->>R: results + failure
            R-->>E: revised tail
        end
    end
    E-->>U: final answer / partial
```

---

## 11. Installation & Configuration
- **Deps:** LangGraph, LLM SDK, tools (#02), checkpointer, `pytest`.
- **Env:** `MAX_STEPS`, `MAX_REPLANS`, `REQUIRE_PLAN_APPROVAL`.

---

## 12. Execution & Deployment
- Persist plan + progress for resume; expose plan for review pre-execution.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Plan with cycle | rejected |
| T2 | Integration | Clean 5-step plan | completes, goal met |
| T3 | Integration | Step fails midway | replan tail, completes |
| T4 | Integration | Repeated replans | capped, partial result |
| T5 | Safety | Destructive step | confirmation required |
| T6 | Trajectory | Plan vs golden plan | structural match |

---

## 14. Results, Limitations, Improvements
- **Results:** coherent long-horizon execution with auditable plans and robust replanning.
- **Limitations:** upfront plans can be wrong; over-planning simple tasks.
- **Improvements:** adaptive plan/no-plan choice; ToT planner (#09); HITL approval (#39); decomposition (#12).

---

## 15. Conclusion & References
Plan-and-execute trades per-step reactivity for long-horizon coherence and pre-action auditability,
with replanning closing the plan-reality gap. **References:** Plan-and-Solve, LLMCompiler, BabyAGI;
sibling **#09** (ToT), **#12** (decomposition), **#39** (HITL).
