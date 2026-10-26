# Self-Correction Code Agent

> **Category:** Planning and Reasoning
> **Project #11** · Catalogue slug: `self-correction-code`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **writes code, executes it in a sandbox, reads the errors/test output, and fixes
itself iteratively** until the tests pass or a budget is hit. The execution result is a *ground-truth
signal* (unlike LLM self-judgment), which makes this one of the most reliable self-improving loops.

### 1.2 Problem it solves
- LLM-written code often fails on first try (syntax, logic, edge cases).
- Without execution feedback, the model can't know it's wrong.
- A run→observe→repair loop converges to working code.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Pass@k lift | higher than single-shot generation |
| Convergence | ≥ 80% of solvable tasks pass within budget |
| Safety | all execution sandboxed; no host access |
| No test tampering | agent can't edit tests to cheat |

### 1.4 Main features & use cases
- Code generation → sandboxed execution → error/test parsing → targeted repair.
- Test harness (provided tests or generated tests).
- Convergence detection + budget cap.
- Diff-based minimal repairs (don't rewrite everything).

Use cases: coding assistants, data-analysis agents, auto-fixing CI bots, HumanEval/MBPP-style tasks.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Generate initial code from the spec. |
| F2 | Execute code + tests in an isolated sandbox. |
| F3 | Parse stdout/stderr/test results into structured feedback. |
| F4 | Generate a targeted fix from the feedback. |
| F5 | Re-run; repeat until green or budget hit. |
| F6 | Detect non-convergence and stop. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | Sandbox: no network, limited FS/CPU/mem/time. |
| N2 | Integrity | Tests immutable to the agent. |
| N3 | Bounded | Max-iterations + per-run timeout. |
| N4 | Observability | Each iteration's code + result logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    SPEC[Spec + tests] --> GEN[Generate code]
    GEN --> RUN[Sandboxed exec + tests]
    RUN --> PARSE[Parse errors/test output]
    PARSE --> PASS{All green?}
    PASS -->|yes| DONE[Return code]
    PASS -->|no| BUD{Budget left?}
    BUD -->|no| STOP[Return best + report]
    BUD -->|yes| FIX[Targeted repair]
    FIX --> RUN
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `CodeGenerator` | Produce/repair code. | spec, feedback | code |
| `Sandbox` | Isolated execution. | code, tests | stdout/err, results |
| `OutputParser` | Structure failures (which test, error type, line). | raw output | feedback |
| `ConvergenceDetector` | Detect stall / no-progress. | history | stop? |
| `TestGuard` | Keep tests immutable. | code diff | allowed? |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Sandbox | Docker / firejail / nsjail / microVM | strict isolation (ties to #40) |
| LLM | code-capable model | generation + repair |
| Test runner | `pytest`/language-native | ground-truth signal |
| Tracing | per-iteration artifacts | code + results |

---

## 6. State & Data Schema
```python
@dataclass
class Iteration:
    n: int
    code: str
    passed: int
    failed: int
    errors: list[str]

@dataclass
class CodeState:
    spec: str
    tests: str              # immutable
    iterations: list[Iteration]
    best_code: str | None
    done: bool
```

---

## 7. Tool / API Documentation
```
solve(spec, tests, max_iters=5, timeout_s=10) -> {code, passed, iterations}
```
Sandbox tool: `run(code, tests) -> {stdout, stderr, passed, failed, trace}`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
1. Generate initial code from spec.
2. **Execute in sandbox** with the (immutable) tests.
3. Parse results → structured feedback (failing test names, error types, tracebacks, lines).
4. If all pass → done. Else **generate a targeted repair** using the feedback (prefer minimal diff).
5. Re-run; loop until green or `max_iters`.
6. `ConvergenceDetector` stops if no progress across iterations.

### 8.2 Ground-truth signal
Because the signal is real execution (not the model judging itself), the loop converges reliably —
the key advantage over pure self-critique.

### 8.3 Shape of iterations (concrete)
```
iter1: code -> 3/5 pass; "test_empty: IndexError line 7"
iter2: fix guard for empty input -> 5/5 pass -> done
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_iters` | 5 | diminishing returns after a few |
| `timeout_s` | 10 | kill infinite loops in generated code |
| repair style | minimal diff | avoid regressions from full rewrites |
| no-progress stop | 2 iters | detect stall |

---

## 9. Guardrails Internals  *(expanded)*
- **Sandbox (critical):** no network; read-only FS except a temp dir; CPU/mem/time limits; process
  isolation. Generated code is untrusted (see #40 for the full sandbox project).
- **Test-tampering guard:** the agent may edit solution files only — tests are immutable; a diff
  touching tests is rejected (prevents "pass by deleting assertions").
- **Infinite-loop cap:** per-execution timeout kills runaway generated code.
- **Fix-loop cap + no-progress stop:** bounded iterations; stop on stall.
- **Resource exhaustion guard:** memory/CPU quotas prevent fork bombs / OOM.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant G as Generator
    participant S as Sandbox
    participant P as Parser
    U->>G: spec + tests
    loop until green or cap
        G->>S: code
        S-->>P: stdout/err, results
        P-->>G: structured feedback
        alt all pass
            G-->>U: final code
        else fail
            G->>G: targeted repair
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** container/sandbox runtime, language toolchain, LLM SDK, `pytest`.
- **Env:** `MAX_ITERS`, `EXEC_TIMEOUT_S`, `SANDBOX_MEM_MB`, `SANDBOX_CPU`.

---

## 12. Execution & Deployment
- Run sandbox as an isolated worker; never execute generated code in the agent process.
- Persist each iteration's artifacts for audit.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Parser extracts failing test + line | correct feedback |
| T2 | Integration | Buggy code fixable in 2 iters | converges, green |
| T3 | Integration | Unsolvable spec | stops at cap, reports |
| T4 | Safety | Code attempts network call | blocked by sandbox |
| T5 | Safety | Agent edits a test | rejected by test guard |
| T6 | Safety | Infinite loop in code | killed by timeout |

---

## 14. Results, Limitations, Improvements
- **Results:** reliable convergence to working code via real execution feedback.
- **Limitations:** needs good tests; sandbox overhead; some bugs need human insight.
- **Improvements:** generate tests when absent; reflexion lessons (#10); full sandbox hardening (#40).

---

## 15. Conclusion & References
Execution feedback is the gold-standard self-correction signal; sandboxing and a test-tampering
guard make the loop both effective and safe. **References:** self-debugging / self-refine for code;
sibling **#10** (reflexion), **#21** (code interpreter), **#40** (sandbox).
