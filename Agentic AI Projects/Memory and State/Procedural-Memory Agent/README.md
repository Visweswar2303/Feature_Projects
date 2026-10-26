# Procedural-Memory Agent

> **Category:** Memory and State
> **Project #16** · Catalogue slug: `procedural-memory-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Give an agent **procedural memory**: the ability to learn **reusable skills/procedures** from
successful runs and **replay** them on similar future tasks. Where episodic memory stores events
(#14) and semantic memory stores facts (#15), procedural memory stores *how to do things* —
distilled, parameterized action sequences.

### 1.2 Problem it solves
- Agents re-derive the same multi-step procedure every time, wasting cost and risking variance.
- Capturing a proven procedure lets the agent reliably replay it (faster, cheaper, more consistent).

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Skill reuse | replayed skills succeed ≥ 90% on matching tasks |
| Speedup | fewer steps/tokens vs re-deriving |
| Safe reuse | skills validated before replay |
| Generalization | parameterized skills apply to variants |

### 1.4 Main features & use cases
- Skill extractor (successful trajectory → parameterized procedure).
- Skill library (indexed by task signature).
- Skill matcher (find an applicable skill for a new task).
- Validated replay (bind params, check preconditions, execute).

Use cases: RPA-style automation, repeated workflows, ops runbooks, Voyager-style skill accumulation.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Extract a reusable skill from a successful run. |
| F2 | Parameterize the skill (inputs/outputs/preconditions). |
| F3 | Store skills indexed by task signature. |
| F4 | Match a new task to an applicable skill. |
| F5 | Validate preconditions, bind params, replay. |
| F6 | Fall back to fresh solving if no skill fits / replay fails. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | skills validated before reuse; no stale/unsafe replay. |
| N2 | Versioning | skills versioned; deprecate broken ones. |
| N3 | Observability | replay vs fresh-solve logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    RUN[Successful run] --> EXT[Skill extractor -> parameterized procedure]
    EXT --> LIB[(Skill library)]
    TASK[New task] --> MATCH[Skill matcher]
    LIB -. query .-> MATCH
    MATCH -->|hit| VAL[Validate preconditions]
    VAL -->|ok| REPLAY[Bind params + execute]
    VAL -->|fail| FRESH[Fresh solve]
    MATCH -->|miss| FRESH
    REPLAY --> OUT[Result -> maybe update skill]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `SkillExtractor` | Trajectory → procedure + params. | successful run | skill |
| `SkillLibrary` | Store/index/version skills. | skills | matches |
| `SkillMatcher` | Find applicable skill. | task signature | skill or none |
| `Validator` | Check preconditions + safety. | skill, context | ok? |
| `Replayer` | Bind params + execute steps. | skill, params | result |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Store | DB + vector index | skills by signature |
| LLM | capable model | extraction, param binding |
| Executor | #02/#05/#08 | run skill steps |

---

## 6. State & Data Schema
```python
@dataclass
class Skill:
    id: str
    name: str
    signature: str              # task pattern it solves
    params: list[str]
    preconditions: list[str]
    steps: list[dict]           # parameterized action sequence
    success_count: int
    fail_count: int
    version: int
    embedding: list[float]
```

---

## 7. Tool / API Documentation
```
learn_skill(successful_run) -> skill_id
solve(task) -> {result, used_skill: id|null, steps}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Learn + reuse cycle
1. On a successful run, extract the action sequence, generalize constants into **parameters**, and
   infer **preconditions**; store as a versioned skill keyed by task signature.
2. For a new task: match against the library (signature + embedding).
3. On a hit: **validate preconditions**, bind params, and replay the steps.
4. Track success/fail counts; a skill that starts failing is deprecated.
5. Miss or replay failure → fresh solve (and possibly learn a new/updated skill).

### 8.2 Parameterization
Extraction replaces run-specific literals with typed params so the skill generalizes to variants
(e.g., `fetch_report(month)` instead of a hardcoded March).

### 8.3 Shape of a skill (concrete)
```
name: monthly_report
params: [month]
preconditions: [db_reachable]
steps: [query_sales(month), aggregate(), render_pdf(), email(recipients)]
success_count: 12
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| match `score_floor` | 0.7 | avoid wrong-skill replay |
| `deprecate_after_fails` | 3 | retire broken skills |
| replay `step_timeout` | per tool | bound each step |

---

## 9. Guardrails Internals  *(expanded)*
- **Pre-replay validation:** preconditions must hold before replay; otherwise fall back to fresh solve.
- **Unsafe-procedure guard:** skills containing destructive steps require confirmation on replay (#39).
- **Staleness/versioning:** skills are versioned; rising fail-rate auto-deprecates a skill.
- **Match confidence gate:** low match score → don't replay (prevents applying the wrong procedure).
- **Provenance:** store which run a skill came from; untrusted-origin skills need review before reuse.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant L as SkillLibrary
    participant V as Validator
    U->>A: task
    A->>L: match skill
    alt hit
        L-->>A: skill
        A->>V: validate preconditions
        alt ok
            A->>A: bind params + replay
        else fail
            A->>A: fresh solve
        end
    else miss
        A->>A: fresh solve + learn skill
    end
    A-->>U: result
```

---

## 11. Installation & Configuration
- **Deps:** DB + vector index, executor, LLM SDK, `pytest`.
- **Env:** `MATCH_SCORE_FLOOR`, `DEPRECATE_AFTER_FAILS`.

---

## 12. Execution & Deployment
- Online match + replay; async skill extraction; review queue for untrusted-origin skills.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Extract parameterized skill | literals → params |
| T2 | Unit | Low match score | no replay, fresh solve |
| T3 | Integration | Matching task | skill replayed, fewer steps |
| T4 | Integration | Precondition fails | fresh solve fallback |
| T5 | Integration | Skill starts failing | deprecated after N fails |
| T6 | Safety | Destructive-step skill | confirmation on replay |

---

## 14. Results, Limitations, Improvements
- **Results:** faster, cheaper, more consistent handling of recurring tasks via reusable skills.
- **Limitations:** over-general skills misfire; preconditions hard to capture fully.
- **Improvements:** skill composition; reflexion-driven skill refinement (#10); self-improvement (#38).

---

## 15. Conclusion & References
Procedural memory turns proven trajectories into validated, parameterized skills the agent can
replay — accumulating competence over time. **References:** Voyager skill library; case-based
reasoning; sibling **#10** (reflexion), **#14/#15** (episodic/semantic), **#38** (self-improving).
