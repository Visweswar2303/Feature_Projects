# Hierarchical Agent Teams

> **Category:** Multi-Agent Orchestration
> **Project #29** · Catalogue slug: `hierarchical-teams`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Scale the supervisor-worker pattern (#27) into **nested hierarchies**: a top supervisor delegates to
**sub-supervisors**, each managing their own team of workers. This handles tasks too large for a flat
team by recursively decomposing both the *work* and the *management*, like an org chart.

### 1.2 Problem it solves
- A single supervisor over many workers becomes a bottleneck and loses focus.
- Large tasks need layered delegation: teams own sub-domains, report up.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Scalable delegation | handle larger tasks than flat #27 |
| Bounded depth | no runaway nesting |
| Deadlock-free | detect cross-team stalls |
| Correct roll-up | sub-team results aggregate to the top answer |

### 1.4 Main features & use cases
- Top supervisor → sub-supervisors → workers (N levels).
- Team-local shared state + cross-team handoff protocol.
- Roll-up aggregation from leaves to root.
- Depth + loop guards across levels.

Use cases: large software projects, multi-domain research, complex ops, enterprise workflows.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Top supervisor splits work into team-level sub-tasks. |
| F2 | Sub-supervisors manage their own workers (recursive #27). |
| F3 | Team-local state; cross-team handoff where needed. |
| F4 | Roll up sub-team results to the parent. |
| F5 | Enforce nesting-depth + turn budgets per level. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | depth + per-level turn caps. |
| N2 | Isolation | team-scoped state/permissions. |
| N3 | Liveness | deadlock/loop detection across teams. |
| N4 | Observability | full org-tree trace. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TOP[Top Supervisor] --> S1[Sub-Supervisor A]
    TOP --> S2[Sub-Supervisor B]
    S1 --> A1[Worker]
    S1 --> A2[Worker]
    S2 --> B1[Worker]
    S2 --> B2[Worker]
    A1 --> S1
    A2 --> S1
    B1 --> S2
    B2 --> S2
    S1 --> TOP
    S2 --> TOP
    TOP --> OUT[Aggregated answer]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `TopSupervisor` | Split into team sub-tasks; aggregate. | task | answer |
| `SubSupervisor` | Manage a team (recursive #27). | team sub-task | team result |
| `Worker` | Leaf specialist. | sub-task | result |
| `TeamState` | Team-local shared state (#19 scope). | messages | state |
| `HandoffProtocol` | Cross-team transfer. | request | handoff |
| `LivenessGuard` | Depth + deadlock detection. | graph | ok/stop |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Orchestration | nested LangGraph subgraphs | teams as subgraphs |
| State | scoped shared memory (#19) | per-team isolation |
| Agents | #27 units | reused recursively |

---

## 6. State & Data Schema
```python
@dataclass
class TeamNode:
    id: str
    level: int
    role: str               # top | sub-supervisor | worker
    children: list[str]
    result: Any
    status: str

@dataclass
class HierState:
    tree: dict[str, TeamNode]
    depth_limit: int
    per_level_turns: int
```

---

## 7. Tool / API Documentation
```
run(task, org_spec, depth_limit=3) -> {answer, org_trace}
```
`org_spec` declares the team structure + each node's agent/tools.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Nested control flow
Each level runs a #27 supervisor loop, but a "worker" at level L may itself be a sub-supervisor
running its own #27 loop over level L+1. Results roll up: leaf → sub-supervisor aggregation →
top-supervisor aggregation → final answer.

### 8.2 Team isolation + handoff
Each team has **scoped** shared state (#19). Cross-team needs go through an explicit **handoff
protocol** (a team requests input from a sibling via the common parent), preventing uncontrolled
cross-talk.

### 8.3 Shape of a run (concrete)
```
task: "ship feature": top -> {backend team, frontend team, QA team}
backend sub-sup -> {api worker, db worker} -> result
frontend sub-sup -> {ui worker, state worker} -> result
QA depends on both (handoff via top) -> top aggregates -> done
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `depth_limit` | 3 | prevent runaway nesting |
| `per_level_turns` | 10 | bound each supervisor |
| team parallelism | configurable | independent teams concurrent |

---

## 9. Guardrails Internals  *(expanded)*
- **Delegation-scope guard:** a team only receives sub-tasks within its domain; it can't escalate
  permissions or reach into sibling teams except via the handoff protocol.
- **Depth guard:** hard nesting limit prevents an infinite management hierarchy.
- **Deadlock/loop detection:** cross-team dependency cycles (team A waits on B waits on A) detected
  and broken (via parent arbitration) or escalated.
- **Per-level turn caps:** each supervisor bounded; prevents a sub-team from stalling the whole run.
- **Scoped state:** team-local memory prevents cross-team leakage (#19).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant T as Top Supervisor
    participant S as Sub-Supervisor
    participant W as Worker
    U->>T: large task
    T->>S: team sub-task
    S->>W: worker sub-task
    W-->>S: result
    S-->>T: team result (rolled up)
    T-->>U: aggregated answer
```

---

## 11. Installation & Configuration
- **Deps:** LangGraph subgraphs, #27 units, scoped shared store (#19), `pytest`.
- **Env:** `DEPTH_LIMIT`, `PER_LEVEL_TURNS`.

---

## 12. Execution & Deployment
- Teams as independently-scalable subgraphs; scoped credentials per team; full org-tree tracing.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Integration | Two-team task | both teams produce results, aggregated |
| T2 | Integration | Nested sub-team | correct roll-up |
| T3 | Safety | Depth limit | nesting halts |
| T4 | Liveness | Cross-team dependency cycle | detected + broken |
| T5 | Safety | Cross-team state access | denied except via handoff |

---

## 14. Results, Limitations, Improvements
- **Results:** scalable decomposition of large tasks via layered teams with isolation + liveness guards.
- **Limitations:** coordination overhead; errors compound across levels; harder to debug.
- **Improvements:** dynamic team formation; load-based routing; strong observability (#48); eval (#44).

---

## 15. Conclusion & References
Hierarchical teams recurse the supervisor pattern to scale both work and management, bounded by depth
and protected by scoping + deadlock detection. **References:** LangGraph hierarchical agent teams,
org-structured multi-agent systems; sibling **#27** (supervisor), **#12** (decomposition), **#19** (shared memory).
