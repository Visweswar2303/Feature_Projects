# Goal-Conditioned Planning Agent

> **Category:** Planning and Reasoning
> **Project #13** · Catalogue slug: `goal-conditioned-planner`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that maintains an **explicit goal with measurable success criteria**, continuously
estimates its **progress toward that goal**, and only stops when the criteria are objectively met.
This directly attacks two classic agent failures: **premature stopping** ("I'm done" when it isn't)
and **goal drift** (wandering off the original objective).

### 1.2 Problem it solves
- Agents often declare success too early or lose sight of the goal over many steps.
- A tracked goal + success criteria + progress estimate provides a principled stop condition.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Premature-stop rate | < 5% (stops only when criteria met) |
| Goal-drift detection | ≥ 90% of drift events flagged |
| Completion accuracy | success-criteria check matches ground truth |
| Progress signal | monotone-ish progress toward goal |

### 1.4 Main features & use cases
- Goal spec: objective + explicit success criteria (checkable).
- Progress estimator: distance-to-goal each step.
- Drift detector: current action vs goal relevance.
- Completion gate: stop only when criteria validated.

Use cases: autonomous tasks (#34), long workflows (#08), anything needing a crisp "done" definition.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Accept/derive explicit success criteria for the goal. |
| F2 | Track goal + criteria in persistent state. |
| F3 | After each step, estimate progress and check criteria. |
| F4 | Detect goal drift (actions not advancing the goal). |
| F5 | Stop only when criteria are validated; else continue. |
| F6 | Prevent premature completion claims. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Rigor | Completion gate is objective, not vibes. |
| N2 | Bounded | step budget as a backstop. |
| N3 | Observability | progress + drift logged per step. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    G[Goal + success criteria] --> STEP[Take a step]
    STEP --> PROG[Estimate progress]
    PROG --> DRIFT{Drift?}
    DRIFT -->|yes| CORR[Re-anchor to goal]
    CORR --> STEP
    DRIFT -->|no| CRIT{Criteria met?}
    CRIT -->|no| BUD{Budget left?}
    BUD -->|yes| STEP
    BUD -->|no| PARTIAL[Report incomplete]
    CRIT -->|yes| VALID[Validate criteria]
    VALID -->|pass| DONE[Done]
    VALID -->|fail| STEP
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `GoalSpec` | Hold objective + checkable criteria. | user goal | goal state |
| `Stepper` | Execute one action (wraps #02/#08). | state | step result |
| `ProgressEstimator` | Distance-to-goal estimate. | state | progress score |
| `DriftDetector` | Action-vs-goal relevance. | action, goal | drift flag |
| `CompletionGate` | Validate criteria objectively. | state | met? |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Loop | #08 plan-execute or #05 graph | underlying executor |
| LLM | capable model | progress/drift/criteria judging |
| Validators | rules + LLM judge (#46) | criteria checks |

---

## 6. State & Data Schema
```python
@dataclass
class Goal:
    objective: str
    criteria: list[str]          # each independently checkable
    criteria_status: dict[str, bool]

@dataclass
class GoalState:
    goal: Goal
    step: int
    progress: float              # 0..1
    drift_events: int
    done: bool
```

---

## 7. Tool / API Documentation
```
run(objective, criteria=None, max_steps=25) -> {answer, criteria_status, progress}
```
If `criteria` is None, the agent derives checkable criteria first.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
1. Establish goal + **explicit success criteria** (derive if not given).
2. Take a step (via the underlying executor).
3. **Estimate progress** (0–1) toward criteria.
4. **Drift check**: if the step didn't advance any criterion, flag drift and re-anchor.
5. **Completion gate**: check each criterion; only stop when all validated.
6. Backstop: stop at `max_steps` with an explicit incomplete report.

### 8.2 Criteria as the stop condition
Completion is a function of *validated criteria*, not the model saying "done". Each criterion is
independently checked (rule or judge), preventing premature stops.

### 8.3 Shape per step (concrete)
```
goal: "Book a flight under $500, morning departure, aisle seat"
criteria: [price<500, departs_before_noon, seat==aisle]
step k: found flight $480, 09:10, window -> criteria {price:ok, time:ok, seat:NO}
-> not done -> continue to change seat -> all ok -> validate -> done
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_steps` | 25 | backstop |
| `drift_patience` | 2 | consecutive non-progress → re-anchor |
| progress check | every step | tight feedback |

---

## 9. Guardrails Internals  *(expanded)*
- **Premature-completion guard:** stop requires *all* criteria validated; "done" claims without
  validation are rejected and the loop continues.
- **Goal-drift detection:** steps that don't advance any criterion trigger re-anchoring to the goal.
- **Success-criteria validation:** objective checks (rules + judge) — not self-report.
- **Step backstop:** bounded steps prevent infinite pursuit.
- **Scope guard:** new sub-goals must map to a criterion, or they're out of scope.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant P as ProgressEstimator
    participant C as CompletionGate
    U->>A: objective (+criteria)
    loop until criteria met or budget
        A->>A: step
        A->>P: progress + drift
        A->>C: criteria check
        alt all met
            C-->>A: validated
            A-->>U: done
        else not yet
            A->>A: continue / re-anchor
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** executor (#05/#08), LLM SDK, validators/judge (#46), `pytest`.
- **Env:** `MAX_STEPS`, `DRIFT_PATIENCE`.

---

## 12. Execution & Deployment
- Persist goal + criteria_status for resume; surface progress for UX.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Criteria derivation | checkable criteria produced |
| T2 | Unit | Completion gate on partial | not done |
| T3 | Integration | Multi-criteria goal | stops only when all met |
| T4 | Integration | Premature "done" claim | rejected, continues |
| T5 | Integration | Drifting actions | drift flagged, re-anchored |
| T6 | Integration | Unreachable goal | budget stop, incomplete report |

---

## 14. Results, Limitations, Improvements
- **Results:** crisp, objective completion with drift resistance — fewer false "done"s.
- **Limitations:** criteria must be expressible/checkable; progress estimates are noisy.
- **Improvements:** learned progress models; feed into autonomous agents (#34) and eval (#44).

---

## 15. Conclusion & References
Making the goal and its success criteria explicit converts "when do I stop?" from guesswork into an
objective gate, directly fixing premature stopping and drift. **References:** goal-conditioned
agents, success-criteria / rubric grounding; sibling **#08** (plan-execute), **#34** (autonomous), **#46** (judge).
