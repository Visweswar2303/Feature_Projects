# Hierarchical Task Decomposer

> **Category:** Planning and Reasoning
> **Project #12** · Catalogue slug: `task-decomposer`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that solves a complex goal by **recursively decomposing** it into a tree of
sub-tasks, solving the leaves, and **aggregating** results bottom-up. Sub-tasks may have
dependencies; independent sub-tasks can run in parallel. This is divide-and-conquer for agents.

### 1.2 Problem it solves
- Some goals are too big for one plan or one context window.
- Decomposition localizes reasoning (each sub-task is small and focused) and enables parallelism.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Decomposition quality | sub-tasks are independent + collectively complete |
| Bounded depth | no runaway recursion |
| Correct aggregation | parent result faithfully combines children |
| Parallel speedup | independent sub-tasks run concurrently |

### 1.4 Main features & use cases
- Recursive decomposer (goal → sub-goals, with a stop/leaf criterion).
- Dependency graph among sub-tasks.
- Leaf solver (single-step or a sub-agent).
- Bottom-up aggregator (synthesize child results into the parent answer).

Use cases: writing long reports, large refactors, research questions, project planning.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Decide if a task is a leaf (solve) or compound (decompose). |
| F2 | Decompose a compound task into sub-tasks + dependencies. |
| F3 | Solve leaves (tool/sub-agent). |
| F4 | Execute sub-tasks respecting dependencies; parallelize independents. |
| F5 | Aggregate child results into the parent result. |
| F6 | Enforce max recursion depth + total-node budget. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | depth + node caps. |
| N2 | Parallelism | concurrent independent sub-tasks. |
| N3 | Coherence | aggregation preserves intent, avoids contradictions. |
| N4 | Observability | full task tree logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    GOAL[Goal] --> LEAF{Leaf or compound?}
    LEAF -->|leaf| SOLVE[Solve leaf]
    LEAF -->|compound| DEC[Decompose -> sub-tasks + deps]
    DEC --> SCHED[Schedule by dependency]
    SCHED --> REC[Recurse on each sub-task]
    REC --> AGG[Aggregate child results]
    AGG --> UP[Return to parent]
    SOLVE --> UP
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `LeafClassifier` | Leaf vs compound decision. | task | classification |
| `Decomposer` | Produce sub-tasks + deps. | compound task | sub-task graph |
| `Scheduler` | Topological + parallel execution. | sub-task graph | ordered/parallel runs |
| `LeafSolver` | Solve atomic tasks. | leaf task | result |
| `Aggregator` | Combine child results. | child results | parent result |
| `TreeStore` | Track the task tree + status. | tasks | tree |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Orchestration | LangGraph (#05) / recursion + task queue | tree execution |
| Concurrency | `asyncio` | parallel sibling sub-tasks |
| LLM | capable model | decompose + aggregate |
| Sub-agents | #02/#08 | leaf solving |

---

## 6. State & Data Schema
```python
@dataclass
class Task:
    id: str
    parent: str | None
    description: str
    kind: str              # leaf | compound
    depends_on: list[str]
    status: str
    result: Any

@dataclass
class DecompState:
    tasks: dict[str, Task]
    root: str
    depth_limit: int
    node_limit: int
```

---

## 7. Tool / API Documentation
```
solve(goal, max_depth=4, max_nodes=50) -> {answer, task_tree}
```
`LeafSolver` may call tools (#02) or spawn sub-agents.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow (recursive)
1. Classify the task: leaf → solve and return; compound → decompose.
2. Decompose into sub-tasks with a dependency graph; check depth/node budgets.
3. Schedule: run dependency-free sub-tasks in parallel; block dependents until inputs ready.
4. Recurse into each sub-task.
5. **Aggregate** children's results into the parent's result and return up.

### 8.2 Dependency handling
Sub-tasks form a DAG; the scheduler runs a topological order and parallelizes independent branches.

### 8.3 Shape of a tree (concrete)
```
goal: "Write a market report on EVs"
├─ research demand (leaf)        ┐ parallel
├─ research supply chain (leaf)  ┘
├─ analyze trends (dep: demand, supply)
└─ write report (dep: analyze)   -> aggregate all -> final report
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_depth` | 4 | prevent over-decomposition |
| `max_nodes` | 50 | total sub-task cap |
| `parallelism` | 8 | concurrent leaves |
| decomposer `temperature` | 0.3 | structured splits |

---

## 9. Guardrails Internals  *(expanded)*
- **Depth guard:** hard `max_depth` so recursion can't explode.
- **Scope-creep guard:** each sub-task must trace to the parent goal; reject off-goal sub-tasks.
- **Dependency-cycle detection:** reject decompositions that create cycles.
- **Node budget:** total sub-task cap across the tree.
- **Aggregation consistency:** detect contradictions among child results before synthesizing.
- **Failure handling:** a failed leaf → retry/replace (ties to #07) or mark partial; parent aggregates
  with explicit gaps rather than fabricating.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant D as Decomposer
    participant S as Scheduler
    participant L as LeafSolver
    participant A as Aggregator
    U->>D: goal
    D-->>S: sub-task DAG
    par independent leaves
        S->>L: solve leaf
        L-->>S: result
    end
    S->>A: child results
    A-->>U: aggregated answer
```

---

## 11. Installation & Configuration
- **Deps:** orchestration lib, `asyncio`, LLM SDK, `pytest`.
- **Env:** `MAX_DEPTH`, `MAX_NODES`, `PARALLELISM`.

---

## 12. Execution & Deployment
- Persist the task tree for resume; stream leaf completions for progress UX.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Leaf classification | atomic task → leaf |
| T2 | Unit | Dependency cycle | rejected |
| T3 | Integration | Goal with parallel leaves | concurrent execution |
| T4 | Integration | Dependent chain | correct ordering |
| T5 | Integration | Depth limit | decomposition halts |
| T6 | Integration | Failed leaf | partial aggregation, no fabrication |

---

## 14. Results, Limitations, Improvements
- **Results:** large goals solved via bounded divide-and-conquer with parallel speedup.
- **Limitations:** bad decomposition cascades; aggregation can blur details.
- **Improvements:** hierarchical multi-agent teams (#29); plan-execute per node (#08); eval (#44).

---

## 15. Conclusion & References
Recursive decomposition localizes reasoning and unlocks parallelism, bounded by depth/node budgets
and a scope-creep guard. **References:** least-to-most / decomposed prompting, HTN planning;
sibling **#08** (plan-execute), **#29** (hierarchical teams), **#07** (recovery).
