# Task-Success Benchmark Runner

> **Category:** Agent Evaluation
> **Project #45** · Catalogue slug: `task-success-benchmark`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **benchmark runner** that executes an agent against **task suites** (tool-use, web, coding,
reasoning) in **isolated, resettable environments** and measures **task success rate**. Where the
trajectory harness (#44) scores *how* an agent behaves, this project measures *whether it accomplishes
tasks* at scale, reproducibly, with proper environment isolation.

### 1.2 Problem it solves
- You need an objective, repeatable "does it work?" number across many tasks and agent versions.
- Agent benchmarks require clean environment setup/reset per task, or state leaks corrupt results.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Reproducibility | same agent+suite → stable success rate |
| Isolation | per-task environment reset; no leakage |
| Coverage | multiple task types/suites |
| Fair timing | step/time caps uniform across agents |

### 1.4 Main features & use cases
- Task suite loader (tasks with setup, success-checker, teardown).
- Isolated environment provisioning + reset per task.
- Agent runner with uniform caps; success verification.
- Aggregate report (success rate, by-category, failures).

Use cases: model/prompt comparison, release gates, leaderboard-style evaluation, regression (#47).

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Load task suites (setup/checker/teardown per task). |
| F2 | Provision an isolated environment per task. |
| F3 | Run the agent under uniform step/time caps. |
| F4 | Verify success via the task's checker. |
| F5 | Reset/teardown between tasks. |
| F6 | Aggregate + report success rates. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Isolation | no cross-task state leakage. |
| N2 | Reproducibility | fixed seeds; pinned envs. |
| N3 | Scalability | run many tasks in parallel. |
| N4 | Fairness | identical caps/conditions per agent. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    SUITE[(Task suite)] --> LOAD[Load task]
    LOAD --> PROV[Provision isolated env + setup]
    PROV --> RUN[Run agent - uniform caps]
    RUN --> CHECK[Success checker]
    CHECK --> TEAR[Teardown/reset]
    TEAR --> NEXT{More tasks?}
    NEXT -->|yes| LOAD
    NEXT -->|no| AGG[Aggregate report]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `SuiteLoader` | Load tasks + checkers. | suite | tasks |
| `EnvProvisioner` | Isolated env + setup (via #40). | task | env |
| `AgentRunner` | Run agent with caps. | task, env | run result |
| `SuccessChecker` | Verify task outcome. | result, env | pass/fail |
| `Resetter` | Teardown between tasks. | env | clean |
| `Reporter` | Aggregate metrics. | results | report |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Env | containers/sandbox (#40) | isolation + reset |
| Suites | AgentBench/WebArena/SWE-bench-style | tasks + checkers |
| Runner | parallel workers | scale |
| Report | metrics + dashboards | results |

---

## 6. State & Data Schema
```python
@dataclass
class Task:
    id: str
    category: str
    prompt: str
    setup: callable
    success_check: callable
    max_steps: int
    time_budget_s: int

@dataclass
class RunResult:
    task_id: str
    success: bool
    steps: int
    elapsed_s: float
    error: str | None

@dataclass
class BenchReport:
    overall: float
    by_category: dict[str, float]
    failures: list[RunResult]
```

---

## 7. Tool / API Documentation
```
run_suite(agent, suite, parallelism=4) -> BenchReport
run_task(agent, task) -> RunResult
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *harness mechanics in place of a reasoning loop*

### 8.1 Per-task lifecycle
1. **Provision** a fresh isolated environment (via #40) and run the task's **setup** (seed files, DB,
   mock services).
2. **Run** the agent on the task prompt under **uniform caps** (same max-steps/time for every agent).
3. **Check success** with the task's deterministic checker (file exists? DB row correct? answer matches?).
4. **Teardown/reset** so the next task starts clean.
5. Aggregate pass/fail + timing across the suite.

### 8.2 Isolation (the integrity core)
Each task gets its own environment; state never leaks between tasks (a file written in task 3 can't
help task 4). This is what makes results trustworthy and reproducible.

### 8.3 Shape of a run (concrete)
```
task web-07 (category: web): setup mock shop -> agent must buy item X under $Y
run (cap 20 steps) -> checker: order record exists + price<Y -> PASS
teardown mock shop; next task clean
```

### 8.4 Tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `parallelism` | 4 | throughput vs resource |
| caps | per task, uniform | fairness |
| seeds | fixed | reproducibility |
| retries | 0 (or N for flaky) | see guardrails |

---

## 9. Guardrails Internals  *(expanded)*
- **Environment-reset integrity:** mandatory teardown + fresh provision per task; a failed reset
  **invalidates** the next result rather than running on dirty state.
- **Flaky-task detection:** optionally run tasks N times; tasks with unstable pass/fail flagged as
  flaky and excluded/annotated (so noise isn't read as signal).
- **Uniform caps:** identical step/time budgets across agents — no agent gets more attempts (fairness).
- **Isolation (#40):** agent actions confined per task; benchmark infra protected from agent code.
- **Ground-truth integrity:** success checkers are deterministic + tamper-proof (agent can't fake success).
- **Timeout = fail:** a task hitting the time/step cap counts as a failure, not a hang.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant R as Runner
    participant E as Env (isolated)
    participant A as Agent
    participant C as Checker
    loop each task (parallel)
        R->>E: provision + setup
        R->>A: run (uniform caps)
        A-->>E: actions
        R->>C: check success
        C-->>R: pass/fail
        R->>E: teardown
    end
    R-->>R: aggregate report
```

---

## 11. Installation & Configuration
- **Deps:** sandbox (#40), task suites, parallel runner, reporting, `pytest`.
- **Env:** `PARALLELISM`, `DEFAULT_MAX_STEPS`, `DEFAULT_TIME_BUDGET_S`, `FLAKY_RERUNS`.

---

## 12. Execution & Deployment
- Run as CI job / scheduled eval; store per-run reports; compare across agent versions (#47).

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Success checker | correct pass/fail |
| T2 | Integration | Full suite run | aggregate report produced |
| T3 | Safety | Dirty env (reset fails) | result invalidated, not run |
| T4 | Integration | Agent hits step cap | counts as fail |
| T5 | Rigor | Flaky task | detected over N reruns |
| T6 | Isolation | Task 3 writes file | task 4 unaffected |

---

## 14. Results, Limitations, Improvements
- **Results:** objective, reproducible task-success numbers across suites and agent versions.
- **Limitations:** success checkers can be gamed/incomplete; env provisioning cost; suite coverage.
- **Improvements:** richer checkers; combine with trajectory scoring (#44); regression tracking (#47); more suites.

---

## 15. Conclusion & References
A benchmark runner answers "does it work, at scale, reproducibly?" — the counterpart to trajectory
quality (#44) — anchored by strict environment isolation and uniform caps. **References:** AgentBench,
WebArena, SWE-bench, τ-bench; sibling **#44** (trajectory), **#40** (sandbox), **#47** (regression).
