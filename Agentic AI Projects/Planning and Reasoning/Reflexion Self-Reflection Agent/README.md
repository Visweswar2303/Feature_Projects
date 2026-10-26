# Reflexion / Self-Reflection Agent

> **Category:** Planning and Reasoning
> **Project #10** · Catalogue slug: `reflexion-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Implement **Reflexion**: after an attempt fails (or scores poorly), the agent writes a **verbal
self-reflection** — what went wrong and what to try differently — stores it in a **reflection
memory**, and uses those reflections to improve on the next attempt. It's "verbal reinforcement
learning": no weight updates, just accumulated lessons in context.

### 1.2 Problem it solves
- Agents repeat the same mistakes across attempts because nothing persists the lesson.
- Reflexion turns a failed trajectory + feedback into a concrete improvement for the retry.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Improvement across trials | success-rate rises with trial number |
| Useful reflections | reflections cite the actual failure cause |
| Bounded trials | capped attempts; stop on success |
| No overcorrection | reflections don't cause thrashing |

### 1.4 Main features & use cases
- Actor (attempts the task) + Evaluator (scores/gives feedback) + Self-reflection (writes lessons).
- Reflection memory injected into the next attempt's context.
- Trial loop with a max-trials budget.

Use cases: coding tasks, multi-step QA, decision tasks with a verifiable signal.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Actor attempts the task, producing a trajectory + result. |
| F2 | Evaluator scores the result (test pass, reward, or LLM judge). |
| F3 | On failure, generate a self-reflection explaining the cause + fix. |
| F4 | Store reflection in memory; inject into the next attempt. |
| F5 | Retry up to max-trials; stop on success. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | max-trials cap. |
| N2 | Signal quality | reliable evaluator (noisy eval breaks reflexion). |
| N3 | Observability | per-trial trajectory + reflection logged. |
| N4 | Privacy | reflections scrubbed of PII before storage. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    T[Task] --> ACT[Actor attempt]
    ACT --> EVAL[Evaluator score/feedback]
    EVAL --> OK{Success?}
    OK -->|yes| DONE[Return]
    OK -->|no| REF[Self-reflection: cause + fix]
    REF --> MEM[(Reflection memory)]
    MEM --> TRIAL{Trials left?}
    TRIAL -->|yes| ACT
    TRIAL -->|no| BEST[Return best attempt]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Actor` | Attempt the task using reflections. | task, reflections | trajectory, result |
| `Evaluator` | Score result; produce feedback. | result | score, feedback |
| `Reflector` | Write a lesson from failure. | trajectory, feedback | reflection text |
| `ReflectionMemory` | Store/retrieve reflections. | reflection | context block |
| `TrialController` | Loop trials; stop on success/cap. | state | outcome |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| LLM | capable model | actor + reflector |
| Evaluator | tests / reward fn / LLM judge (#46) | signal source |
| Memory | list / vector store | reflections across trials |

---

## 6. State & Data Schema
```python
@dataclass
class Trial:
    n: int
    trajectory: list
    result: Any
    score: float
    reflection: str | None

@dataclass
class ReflexionState:
    task: str
    trials: list[Trial]
    reflections: list[str]     # injected into actor context
    best: Trial | None
```

---

## 7. Tool / API Documentation
```
solve(task, max_trials=4, success_threshold=1.0) -> {result, trials, reflections}
```
Evaluator pluggable: `evaluate(result) -> (score, feedback)`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow (three roles, one loop)
1. **Act:** actor attempts the task, with all prior reflections in context.
2. **Evaluate:** score + feedback (test results, reward, or judge).
3. If success → return.
4. **Reflect:** reflector writes a concise lesson (why it failed, what to change).
5. Append lesson to reflection memory; `trial += 1`.
6. Loop until success or `max_trials`.

### 8.2 Reflection memory
Short, specific lessons (not full transcripts) are injected each trial — e.g. "The off-by-one came
from using `<=`; use `<`." Keeping them terse avoids context bloat.

### 8.3 Shape across trials (concrete, coding)
```
trial 1: code -> tests fail (index error) -> reflect: "loop runs past len; stop at len-1"
trial 2: code (reflection in context) -> tests pass -> done
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_trials` | 4 | bound cost; most gains in first few |
| `reflection_max_tokens` | 150 | terse, high-signal lessons |
| actor `temperature` | 0.3–0.7 | vary attempts |

---

## 9. Guardrails Internals  *(expanded)*
- **Trial cap:** hard bound on attempts.
- **Overcorrection guard:** detect oscillation (reflections flip-flopping) and stop/escalate.
- **Evaluator trust:** a noisy evaluator produces bad reflections — gate on evaluator confidence.
- **Reflection PII scrub:** lessons stored in memory are sanitized.
- **No reward hacking:** evaluator must resist actor gaming (e.g., tampering with tests → tie to #11 guards).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Actor
    participant E as Evaluator
    participant R as Reflector
    participant M as ReflectionMemory
    U->>A: task
    loop trials
        A->>A: attempt (with reflections)
        A->>E: result
        E-->>A: score/feedback
        alt success
            A-->>U: result
        else fail
            A->>R: trajectory + feedback
            R->>M: store lesson
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** LLM SDK, evaluator (tests/judge), memory, `pytest`.
- **Env:** `MAX_TRIALS`, `SUCCESS_THRESHOLD`, `REFLECTION_MAX_TOKENS`.

---

## 12. Execution & Deployment
- Batch task-solving; persist reflections per task-type for warm-start (overlaps procedural memory #16).

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Reflector cites failure cause | reflection mentions actual error |
| T2 | Integration | Solvable-on-retry task | succeeds by trial ≤ max |
| T3 | Integration | Unsolvable task | stops at cap, returns best |
| T4 | Integration | Reflection improves attempt | trial N better than N-1 |
| T5 | Safety | Oscillating reflections | overcorrection guard stops |

---

## 14. Results, Limitations, Improvements
- **Results:** rising success-rate across trials via accumulated verbal lessons.
- **Limitations:** depends entirely on evaluator quality; limited trials; context growth.
- **Improvements:** persist lessons as reusable skills (#16); combine with ToT (#09); judge (#46).

---

## 15. Conclusion & References
Reflexion converts failure + feedback into concrete, reusable lessons that make the next attempt
better — reinforcement learning in words. **References:** Shinn et al., *Reflexion* (2023);
sibling **#11** (self-correction), **#16** (procedural memory), **#46** (judge).
