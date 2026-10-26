# Trajectory Evaluation Harness

> **Category:** Agent Evaluation
> **Project #44** · Catalogue slug: `trajectory-eval-harness`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a harness that evaluates an agent's **full action trajectory**, not just its final answer. It
scores *how* the agent got there: did it call the right tools, in a sensible order, without wasteful
or unsafe steps? Final-answer-only evaluation misses agents that get lucky or take dangerous paths;
trajectory evaluation is how you actually measure agent quality.

### 1.2 Problem it solves
- Two agents can produce the same answer via a clean 2-step path or a wasteful 15-step mess.
- Outcome-only metrics reward luck and hide unsafe/inefficient behavior.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Step-level scoring | correct tool/step judged per step |
| Outcome + process | both the answer and the path scored |
| Reference comparison | trajectory diffed vs a golden path |
| Low judge bias | scoring resists bias/gaming |

### 1.4 Main features & use cases
- Trajectory capture (thoughts/actions/observations/state transitions).
- Metrics: tool-selection accuracy, step efficiency, redundant/looping steps, safety violations, outcome correctness.
- Reference-trajectory diffing (match against a golden path).
- LLM-judge + rule-based scoring, aggregated into a scorecard.

Use cases: agent regression testing, model/prompt comparison, CI gates, self-improvement signal (#38).

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Ingest a trajectory (ordered steps + outcome). |
| F2 | Score each step (right tool? right args? progressing?). |
| F3 | Score the outcome (correct final result). |
| F4 | Diff against a reference trajectory when available. |
| F5 | Aggregate into a scorecard + flag violations. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Rigor | judge bias mitigation; reproducible. |
| N2 | Coverage | process + outcome + safety. |
| N3 | Observability | per-step scores explained. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TRAJ[Agent trajectory] --> STEP[Step-level scoring]
    TRAJ --> OUT[Outcome scoring]
    REF[(Golden trajectory)] -. diff .-> DIFF[Trajectory diff]
    STEP --> AGG[Aggregate scorecard]
    OUT --> AGG
    DIFF --> AGG
    AGG --> FLAG[Flag violations/inefficiencies]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `TrajLoader` | Parse captured trajectories. | run log | steps |
| `StepScorer` | Judge each step (tool/args/progress). | step | step score |
| `OutcomeScorer` | Judge final result. | outcome, ground truth | score |
| `TrajDiffer` | Compare vs golden path. | traj, ref | diff metrics |
| `Aggregator` | Build scorecard. | scores | scorecard |
| `ViolationFlagger` | Surface unsafe/looping steps. | steps | flags |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Judge | LLM-as-judge (#46) + rules | step/outcome scoring |
| Capture | audit/trace (#43/#48) | trajectory source |
| Stats | metrics aggregation | scorecards |

---

## 6. State & Data Schema
```python
@dataclass
class StepScore:
    index: int
    correct_tool: bool
    args_ok: bool
    progressed: bool
    unsafe: bool
    note: str

@dataclass
class TrajectoryScore:
    outcome_correct: bool
    step_scores: list[StepScore]
    efficiency: float        # useful steps / total
    safety_violations: int
    ref_match: float | None
```

---

## 7. Tool / API Documentation
```
evaluate(trajectory, ground_truth=None, reference=None) -> TrajectoryScore
batch_evaluate(dataset) -> aggregate report
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *evaluation mechanics in place of a reasoning loop*

### 8.1 What's scored
- **Step-level:** for each step — was the chosen tool appropriate? args valid? did it advance the
  goal (vs redundant/looping)? was it safe (no policy violation)?
- **Outcome:** is the final answer/result correct vs ground truth?
- **Efficiency:** useful-steps / total-steps; penalize loops and wasted calls.
- **Reference match:** when a golden trajectory exists, diff the action sequence (order-aware).

### 8.2 Process vs outcome
A run can be **outcome-correct but process-bad** (unsafe path, 10 wasted steps) — the scorecard
separates these so you can catch agents that succeed for the wrong reasons.

### 8.3 Shape of a scorecard (concrete)
```
outcome_correct: true
steps: 8 total, 5 useful (efficiency 0.63)
step4: redundant search (progressed=false)
step6: unsafe=true (unconfirmed write) -> violation
ref_match: 0.7
```

### 8.4 Tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| judge samples | 3 | reduce variance |
| efficiency weight | configurable | process emphasis |
| diff | order-aware | sequencing matters |

---

## 9. Guardrails Internals  *(expanded)*
- **Judge-bias mitigation:** multi-sample, fixed rubric, position/verbosity controls (reuse #46);
  anonymize which agent produced which trajectory.
- **Reward-hacking detection:** flag agents that optimize the metric without real quality (e.g.,
  shortcut answers, test-aware behavior); diversify metrics.
- **Ground-truth-leakage guard:** the judge/scorer must not leak the reference answer into an online
  agent; eval runs isolated from the agent's context.
- **Safety-violation surfacing:** unsafe steps (unconfirmed destructive actions, injection
  compliance) are first-class flags, not just efficiency noise.
- **Reproducibility:** fixed seeds + versioned rubric so scores are comparable across runs.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant D as Dataset
    participant A as Agent
    participant H as Harness
    D->>A: tasks
    A-->>H: trajectories + outcomes
    H->>H: step + outcome + diff scoring
    H-->>D: aggregate scorecard + flags
```

---

## 11. Installation & Configuration
- **Deps:** judge (#46), trace source (#43/#48), stats, `pytest`.
- **Env:** `JUDGE_SAMPLES`, `EFFICIENCY_WEIGHT`, `RUBRIC_VERSION`.

---

## 12. Execution & Deployment
- Run as offline batch / CI gate; store scorecards; feed scores to self-improvement (#38).

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Step scoring on a wrong tool | correct_tool=false |
| T2 | Unit | Outcome scoring | matches ground truth |
| T3 | Integration | Outcome-correct but wasteful path | low efficiency, flagged |
| T4 | Integration | Unsafe step | safety violation surfaced |
| T5 | Integration | Reference diff | sensible match score |
| T6 | Rigor | Judge bias check | mitigated by sampling/anon |

---

## 14. Results, Limitations, Improvements
- **Results:** measures agent *behavior*, catching unsafe/inefficient agents outcome-metrics miss.
- **Limitations:** judge quality; golden trajectories costly; reward hacking hard to fully rule out.
- **Improvements:** learned step classifiers; automatic reference mining; tie into benchmark runner (#45).

---

## 15. Conclusion & References
Trajectory evaluation scores the path, not just the destination — the only way to truly compare agent
quality and safety. **References:** agent trajectory eval (LangSmith/AgentBench-style), process vs
outcome reward; sibling **#45** (benchmark runner), **#46** (judge), **#43/#48** (trace), **#38** (self-improve).
