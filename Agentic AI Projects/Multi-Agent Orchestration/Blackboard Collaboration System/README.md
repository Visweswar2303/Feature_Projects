# Blackboard Collaboration System

> **Category:** Multi-Agent Orchestration
> **Project #31** · Catalogue slug: `blackboard-system`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **blackboard** multi-agent system: a shared workspace ("blackboard") that all agents read
and write. Agents are **opportunistic contributors** — each watches the blackboard and contributes
when its trigger condition is met, incrementally building the solution. There's no fixed pipeline or
supervisor; coordination is mediated entirely through the shared state.

### 1.2 Problem it solves
- Some problems don't decompose into a fixed order; different specialists should contribute whenever
  they *can*, as the shared solution evolves.
- A blackboard enables loose, data-driven collaboration without rigid routing.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Opportunistic progress | agents contribute when applicable |
| Convergence | blackboard reaches a solved state |
| No write conflicts | concurrent writes handled safely |
| Termination | detect "solved" / no-progress |

### 1.4 Main features & use cases
- Blackboard (structured shared state, versioned via #19).
- Knowledge sources (agents) with trigger conditions.
- Control/scheduler: pick which triggered agent contributes next.
- Termination: solution complete or no agent can contribute.

Use cases: complex analysis, assembly tasks, diagnosis, planning where contribution order is dynamic.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Maintain a structured, versioned blackboard. |
| F2 | Register agents with trigger conditions. |
| F3 | Detect which agents are triggered by current state. |
| F4 | Scheduler selects the next contributor. |
| F5 | Apply the contribution; update blackboard. |
| F6 | Detect solved / no-progress termination. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | concurrent-write correctness (#19). |
| N2 | Liveness | no-progress detection; termination. |
| N3 | Fairness | avoid starving contributors. |
| N4 | Observability | contribution history traced. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    BB[(Blackboard: shared state)] --> MON[Monitor triggers]
    MON --> SEL[Scheduler selects contributor]
    SEL --> AG[Triggered agent contributes]
    AG --> WRITE[Write to blackboard]
    WRITE --> BB
    BB --> TERM{Solved / no progress?}
    TERM -->|no| MON
    TERM -->|yes| OUT[Extract solution]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Blackboard` | Structured versioned state (#19). | writes | state |
| `KnowledgeSource` | Agent + trigger condition. | state | contribution |
| `TriggerMonitor` | Find applicable agents. | state | triggered set |
| `Scheduler` | Pick next contributor. | triggered set | agent |
| `Terminator` | Solved / no-progress check. | history | done? |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Blackboard | shared store (#19) | versioned, concurrency-safe |
| Agents | #02 agents + trigger preds | knowledge sources |
| Scheduler | priority / round-robin | control strategy |

---

## 6. State & Data Schema
```python
@dataclass
class Contribution:
    agent: str
    patch: dict             # what it wrote
    version: int
    ts: datetime

@dataclass
class BlackboardState:
    data: dict              # the evolving solution
    version: int
    history: list[Contribution]
    solved: bool
```

---

## 7. Tool / API Documentation
```
register(agent, trigger_predicate)
run(initial_state, max_cycles=30) -> {solution, contribution_history}
```
Each agent: `trigger(state) -> bool`, `contribute(state) -> patch`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Opportunistic control loop
1. Monitor evaluates every agent's **trigger condition** against the current blackboard.
2. Scheduler picks one triggered agent (by priority / fairness).
3. That agent reads the blackboard and writes a **contribution** (a patch) using CAS (#19).
4. Blackboard version bumps; termination checked (solved, or no agent triggered = stuck).
5. Loop until solved / no-progress / `max_cycles`.

### 8.2 Data-driven coordination
No agent is "called" in a fixed order — the *state itself* decides who can contribute next. This
makes the system flexible and emergent, but needs strong termination + conflict guards.

### 8.3 Shape of a run (concrete)
```
problem: diagnose an outage
bb: {symptoms: [...]}
-> log-agent triggers (symptoms present) -> adds candidate causes
-> metric-agent triggers -> narrows causes
-> root-cause-agent triggers (enough evidence) -> writes diagnosis -> solved
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_cycles` | 30 | bound contributions |
| scheduling | priority+fairness | avoid starvation |
| no-progress stop | 3 cycles | detect stuck |

---

## 9. Guardrails Internals  *(expanded)*
- **Write-conflict guard:** contributions use CAS/versioning (#19); concurrent writers serialize,
  no lost contributions.
- **Stale-read detection:** an agent writing on an outdated version re-reads and recomputes.
- **Contribution validation:** patches validated against the blackboard schema; malformed/off-schema
  contributions rejected.
- **No-progress / loop guard:** if no trigger fires or the state stops changing, terminate (stuck) —
  prevents infinite idle cycling.
- **Starvation guard:** scheduler ensures low-priority triggered agents eventually run.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant S as Scheduler
    participant M as TriggerMonitor
    participant A as Agent
    participant B as Blackboard
    loop until solved/stuck/cap
        M->>B: read state
        M->>S: triggered agents
        S->>A: selected contributor
        A->>B: contribute (CAS write)
        B->>B: version++ + termination check
    end
    B-->>S: solution
```

---

## 11. Installation & Configuration
- **Deps:** shared store (#19), agents + trigger predicates, scheduler, `pytest`.
- **Env:** `MAX_CYCLES`, `SCHEDULING_POLICY`, `NO_PROGRESS_STOP`.

---

## 12. Execution & Deployment
- Central blackboard service; agents as workers polling/subscribed; persist contribution history.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Trigger evaluation | correct triggered set |
| T2 | Concurrency | Two agents write | CAS serializes, no loss |
| T3 | Integration | Diagnosis task | converges to solution |
| T4 | Liveness | No agent triggers | terminates (stuck) |
| T5 | Fairness | Low-priority agent | eventually scheduled |
| T6 | Safety | Off-schema patch | rejected |

---

## 14. Results, Limitations, Improvements
- **Results:** flexible, emergent collaboration for problems without a fixed solution order.
- **Limitations:** harder to predict/debug; termination tuning; scheduler design matters.
- **Improvements:** learned scheduling; hybrid with supervisor for control; observability (#48); eval (#44).

---

## 15. Conclusion & References
The blackboard mediates collaboration entirely through shared state, letting agents contribute
opportunistically — powerful for dynamic problems, guarded by conflict + termination controls.
**References:** blackboard architecture (Hearsay-II), shared-memory multi-agent systems;
sibling **#19** (shared memory), **#27** (supervisor), **#48** (observability).
