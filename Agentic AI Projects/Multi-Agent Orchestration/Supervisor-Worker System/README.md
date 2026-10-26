# Supervisor-Worker System

> **Category:** Multi-Agent Orchestration
> **Project #27** · Catalogue slug: `supervisor-worker`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **supervisor-worker** multi-agent system: a central **supervisor** agent decomposes a task,
**routes** sub-tasks to specialist **worker** agents (each with its own tools/expertise), collects
their outputs, and synthesizes the final result. This is the most common and most controllable
multi-agent topology.

### 1.2 Problem it solves
- One generalist agent with 50 tools is unfocused; specialists with narrow toolsets perform better.
- A supervisor provides central control, routing, and aggregation — easier to reason about than
  free-for-all agent chatter.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Routing accuracy | correct worker chosen ≥ 90% |
| No routing loops | bounded supervisor turns |
| Specialist lift | beats single-generalist baseline |
| Clean aggregation | synthesized answer uses all workers' results |

### 1.4 Main features & use cases
- Supervisor: task decomposition + worker routing + result synthesis.
- Workers: specialist agents (researcher, coder, analyst, writer…), each scoped.
- Message protocol between supervisor and workers (shared state via #19).
- Termination: supervisor decides when the task is done.

Use cases: research pipelines, software tasks, customer ops, anything with distinct specialties.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Supervisor decomposes the task into sub-tasks. |
| F2 | Route each sub-task to the right worker. |
| F3 | Workers execute within their scope and report back. |
| F4 | Supervisor aggregates results + decides next routing. |
| F5 | Terminate when the goal is met. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Control | bounded supervisor turns; no runaway delegation. |
| N2 | Isolation | workers scoped to their role/tools. |
| N3 | Observability | routing + worker outputs traced. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TASK[Task] --> SUP[Supervisor]
    SUP --> R{Route}
    R -->|research| W1[Researcher]
    R -->|code| W2[Coder]
    R -->|analyze| W3[Analyst]
    W1 --> SUP
    W2 --> SUP
    W3 --> SUP
    SUP --> DONE{Goal met?}
    DONE -->|no| R
    DONE -->|yes| OUT[Synthesized answer]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Supervisor` | Decompose, route, aggregate, terminate. | task, results | routing / answer |
| `Worker` | Specialist execution (own tools). | sub-task | result |
| `Router` | Map sub-task → worker. | sub-task | worker id |
| `SharedState` | Pass context/results (#19). | messages | state |
| `Terminator` | Goal-met check. | state | done? |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Orchestration | LangGraph (#05) | supervisor as router node |
| Workers | #02/#08 agents | per-specialty tools |
| State | shared memory (#19) | results handoff |

---

## 6. State & Data Schema
```python
@dataclass
class WorkerResult:
    worker: str
    sub_task: str
    output: Any
    status: str

@dataclass
class SupervisorState:
    task: str
    results: list[WorkerResult]
    turn: int
    max_turns: int
    done: bool
    answer: str | None
```

---

## 7. Tool / API Documentation
```
run(task, workers: dict[name, agent], max_turns=12) -> {answer, routing_trace}
```
Supervisor routing output: `{route_to: worker, sub_task}` or `{finish, answer}`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Supervisor control loop
1. Supervisor reads the task + results-so-far.
2. Emits either a **route** (`worker`, `sub_task`) or **finish** (`answer`).
3. On route: the chosen worker runs its own agent loop on the sub-task, writes its result to shared
   state, and returns control to the supervisor.
4. Supervisor re-evaluates; loop until **finish** or `max_turns`.

### 8.2 Topology
Star: all communication goes through the supervisor (workers don't talk directly). This centralizes
control and makes behavior auditable (contrast with swarm #30).

### 8.3 Shape of a run (concrete)
```
task: "benchmark two libraries and write a recommendation"
sup -> researcher (gather docs) -> sup -> coder (run benchmarks) -> sup
   -> analyst (interpret) -> sup -> finish (recommendation)
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_turns` | 12 | bound delegation rounds |
| worker step caps | per agent | bound each worker |
| supervisor temp | 0.2 | stable routing |

---

## 9. Guardrails Internals  *(expanded)*
- **Role-scope enforcement:** each worker only has its own tools/permissions; the supervisor can't
  grant a worker out-of-scope capabilities.
- **Routing-loop guard:** bounded `max_turns` + detection of ping-pong (same sub-task re-routed
  repeatedly) → force finish or escalate.
- **Message validation:** supervisor↔worker messages validated (well-formed sub-task / result).
- **Aggregation integrity:** final answer must incorporate worker results, not fabricate around gaps.
- **Shared-state safety:** results handoff via the concurrency-safe shared store (#19).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant S as Supervisor
    participant W as Worker
    U->>S: task
    loop until finish/cap
        S->>S: decide route or finish
        alt route
            S->>W: sub-task
            W-->>S: result (-> shared state)
        else finish
            S-->>U: synthesized answer
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** LangGraph, worker agents (#02/#08), shared store (#19), LLM SDK, `pytest`.
- **Env:** `MAX_TURNS`, per-worker caps.

---

## 12. Execution & Deployment
- Supervisor + workers as nodes in one graph; scale workers independently; trace routing.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Routing decision | correct worker |
| T2 | Integration | Multi-specialist task | all workers used, correct answer |
| T3 | Integration | Ping-pong routing | loop guard forces finish |
| T4 | Safety | Worker out-of-scope tool | denied |
| T5 | Integration | Worker failure | supervisor reroutes/handles |

---

## 14. Results, Limitations, Improvements
- **Results:** controllable specialist collaboration that beats a single generalist.
- **Limitations:** supervisor is a bottleneck/single point; routing errors cascade.
- **Improvements:** hierarchical teams (#29); swarm handoff (#30); debate for quality (#28); eval (#44).

---

## 15. Conclusion & References
The supervisor-worker star centralizes decomposition, routing, and synthesis, giving the most
controllable multi-agent topology. **References:** LangGraph multi-agent supervisor, AutoGen
GroupChat manager; sibling **#28** (debate), **#29** (hierarchical), **#30** (swarm), **#19** (shared memory).
