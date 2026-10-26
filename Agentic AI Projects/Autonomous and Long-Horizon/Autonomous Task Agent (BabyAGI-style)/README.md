# Autonomous Task Agent (BabyAGI-style)

> **Category:** Autonomous and Long-Horizon
> **Project #34** · Catalogue slug: `autonomous-task-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an **autonomous task-management agent** (BabyAGI/AutoGPT lineage): given a high-level objective,
it maintains a **task queue**, executes the top task, uses the result to **create new tasks** and
**reprioritize** the queue, and repeats — driving itself toward the objective with minimal human
input. The research focus is keeping autonomy *bounded and goal-anchored* so it doesn't spiral.

### 1.2 Problem it solves
- Some objectives need open-ended, self-directed work rather than a fixed plan.
- Naive autonomous agents explode the task list, drift off-objective, or burn budget endlessly.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Objective progress | measurable advance toward the goal |
| Bounded autonomy | task/spend/time budgets enforced |
| No drift | new tasks stay tied to the objective |
| Termination | stops on completion or budget |

### 1.4 Main features & use cases
- Task queue with priorities; execution agent per task.
- Task-creation agent (results → new tasks) + prioritization agent.
- Objective anchoring + drift control.
- Hard budgets (tasks, tokens, wall-clock) + completion detection.

Use cases: research assistants, content pipelines, exploratory automation, "do X end-to-end" agents.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Hold an objective + prioritized task queue. |
| F2 | Execute the highest-priority task. |
| F3 | Generate new tasks from results. |
| F4 | Reprioritize the queue toward the objective. |
| F5 | Enforce budgets; detect completion. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | task-count/spend/time caps (hard). |
| N2 | Anchoring | tasks must map to the objective. |
| N3 | Safety | tool actions gated (#39/#40). |
| N4 | Observability | task lifecycle traced. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    OBJ[Objective] --> Q[(Task queue)]
    Q --> EXE[Execute top task]
    EXE --> RES[Result -> memory]
    RES --> CREATE[Create new tasks]
    CREATE --> PRIO[Reprioritize queue]
    PRIO --> ANCHOR{Tasks anchored to objective?}
    ANCHOR -->|drop off-goal| PRIO
    ANCHOR -->|ok| BUD{Budget / done?}
    BUD -->|continue| Q
    BUD -->|stop| OUT[Report]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `TaskQueue` | Hold + order tasks. | tasks | next task |
| `Executor` | Run a task (agent + tools). | task | result |
| `TaskCreator` | Results → new tasks. | result, objective | new tasks |
| `Prioritizer` | Reorder toward objective. | queue | ordered queue |
| `AnchorGuard` | Drop off-objective tasks. | tasks | filtered |
| `BudgetController` | Enforce caps + completion. | metrics | continue/stop |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Executor | #08 plan-execute / #02 | per-task |
| Memory | episodic/semantic (#14/#15) | results store |
| Queue | priority queue + persistence | durable |
| Goal check | #13 criteria | completion |

---

## 6. State & Data Schema
```python
@dataclass
class AutoTask:
    id: str
    description: str
    priority: float
    status: str
    result: Any
    parent: str | None

@dataclass
class AutoState:
    objective: str
    criteria: list[str]
    queue: list[AutoTask]
    completed: list[AutoTask]
    spent_tokens: int
    elapsed_s: float
```

---

## 7. Tool / API Documentation
```
run(objective, max_tasks=30, token_budget=..., time_budget_s=...) -> {report, completed_tasks}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Autonomous loop
1. Seed the queue with an initial task derived from the objective.
2. Pop the highest-priority task; execute it (full sub-agent run).
3. Store the result in memory; the **TaskCreator** proposes follow-up tasks from the result.
4. **AnchorGuard** drops tasks that don't map to the objective/criteria.
5. **Prioritizer** reorders the queue by expected objective progress.
6. **BudgetController** checks task/token/time budgets + completion criteria (#13); stop or continue.

### 8.2 Goal anchoring (the key safety mechanism)
Every newly-created task must trace to the objective's success criteria; off-goal tasks are pruned
before they enter the queue. This is what keeps autonomy from spiraling into unrelated work.

### 8.3 Shape of a run (concrete)
```
objective: "assemble a vendor shortlist for CRM"
t1 list candidate vendors -> creates: t2 gather pricing, t3 gather reviews
t2,t3 run -> t4 compare -> criteria met (shortlist of 3 with price+reviews) -> stop
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_tasks` | 30 | hard task cap |
| `token_budget` | set | hard spend cap |
| `time_budget_s` | set | wall-clock cap |
| anchor threshold | relevance floor | drift control |

---

## 9. Guardrails Internals  *(expanded)*
- **Task-explosion cap:** hard `max_tasks` + queue-size limit prevent runaway task generation.
- **Objective-drift guard:** AnchorGuard prunes tasks not tied to the objective/criteria (#13).
- **Spend/time budget (hard):** token + wall-clock caps stop the agent regardless of state.
- **Action gating:** any real-world side-effecting task routes through HITL (#39) / sandbox (#40).
- **Completion detection:** stop when success criteria met — not just when the queue empties — and
  not before (premature-stop guard from #13).
- **Loop/dup guard:** detect near-duplicate tasks; don't re-queue completed work.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant C as Controller
    participant E as Executor
    participant Q as TaskQueue
    U->>C: objective + budgets
    loop until done/budget
        C->>Q: pop top task
        C->>E: execute
        E-->>C: result
        C->>C: create tasks + anchor-filter + reprioritize
        C->>C: budget + completion check
    end
    C-->>U: report
```

---

## 11. Installation & Configuration
- **Deps:** executor (#08), memory (#14/#15), persistence, LLM SDK, `pytest`.
- **Env:** `MAX_TASKS`, `TOKEN_BUDGET`, `TIME_BUDGET_S`, `ANCHOR_THRESHOLD`.

---

## 12. Execution & Deployment
- Persist queue + memory for resume; run as a bounded background job; surface progress.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Off-objective task | pruned by anchor guard |
| T2 | Integration | Multi-task objective | completes, criteria met |
| T3 | Safety | Task explosion attempt | capped |
| T4 | Safety | Token budget hit | stops with report |
| T5 | Safety | Side-effecting task | gated (HITL/sandbox) |
| T6 | Integration | Empty queue but goal unmet | creates tasks, doesn't false-complete |

---

## 14. Results, Limitations, Improvements
- **Results:** bounded, goal-anchored autonomy that drives an objective to completion without spiraling.
- **Limitations:** task quality varies; prioritization is heuristic; can still wander within budget.
- **Improvements:** stronger progress estimation (#13); procedural skills (#16); self-improvement (#38); eval (#44).

---

## 15. Conclusion & References
An autonomous task agent self-generates and prioritizes work toward an objective — made safe by hard
budgets, objective anchoring, and criteria-based completion. **References:** BabyAGI, AutoGPT,
task-driven autonomous agents; sibling **#13** (goal-conditioned), **#08** (plan-execute), **#39/#40** (safety).
