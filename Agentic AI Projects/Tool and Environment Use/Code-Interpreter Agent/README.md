# Code-Interpreter Agent

> **Category:** Tool and Environment Use
> **Project #21** · Catalogue slug: `code-interpreter-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that solves data/compute tasks by **writing and executing code in a sandbox**, reading
the output (values, plots, errors), and iterating. Unlike the self-correction code agent (#11, which
targets passing a test suite), this agent uses code as a **general-purpose tool** to compute answers:
data analysis, math, file transforms, visualizations.

### 1.2 Problem it solves
- LLMs can't reliably do precise arithmetic, data wrangling, or produce charts by "thinking".
- Delegating to a code sandbox gives exact, verifiable computation + artifacts.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Compute correctness | exact results on numeric/data tasks |
| Safe execution | fully sandboxed; no host/network access by default |
| Artifact handling | capture stdout, values, files, plots |
| Iteration | fix-and-rerun on error, bounded |

### 1.4 Main features & use cases
- Persistent kernel/session (variables carry across cells).
- Sandboxed execution with resource limits.
- Rich output capture (text, dataframes, images).
- Error-driven iteration (reuse #07/#11 recovery patterns).

Use cases: data analysis assistant, math solver, file/document transforms, chart generation.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Generate code for the task. |
| F2 | Execute in a sandboxed kernel; keep session state. |
| F3 | Capture stdout/stderr/values/artifacts. |
| F4 | Feed results back; iterate on error. |
| F5 | Return the computed answer + artifacts. |
| F6 | Allow controlled file input/output. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | network off by default; FS/CPU/mem/time limits. |
| N2 | Isolation | per-session isolation; no host access. |
| N3 | Determinism | pinned libs; reproducible. |
| N4 | Observability | code + outputs per cell logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TASK[Task + optional data] --> GEN[Generate code]
    GEN --> EXEC[Sandboxed kernel exec]
    EXEC --> CAP[Capture stdout/values/artifacts]
    CAP --> ERR{Error?}
    ERR -->|yes| FIX[Repair code - bounded]
    FIX --> EXEC
    ERR -->|no| MORE{More steps?}
    MORE -->|yes| GEN
    MORE -->|no| OUT[Answer + artifacts]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `CodeGenerator` | Produce/repair code cells. | task, prior outputs | code |
| `Kernel` | Stateful sandboxed execution. | code | outputs |
| `OutputCapture` | Collect text/values/images/files. | exec result | artifacts |
| `ErrorHandler` | Repair on exception (#07/#11). | error | fixed code |
| `ArtifactStore` | Persist produced files/plots. | artifacts | refs |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Kernel | Jupyter kernel / subprocess | stateful session |
| Sandbox | container / nsjail / microVM | isolation (ties #40) |
| Libraries | pandas/numpy/matplotlib (pinned) | data + viz |
| LLM | code-capable model | generation |

---

## 6. State & Data Schema
```python
@dataclass
class Cell:
    n: int
    code: str
    stdout: str
    error: str | None
    values: dict
    artifacts: list[str]     # file/image refs

@dataclass
class KernelSession:
    session_id: str
    cells: list[Cell]
    variables: dict          # carried state (conceptually)
```

---

## 7. Tool / API Documentation
```
run_code(session_id, code) -> {stdout, error, values, artifacts}
solve(task, data=None, max_cells=6) -> {answer, artifacts, cells}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Compute loop
1. Generate a code cell for the current sub-goal.
2. Execute in the stateful kernel (prior variables available).
3. Capture outputs; on error, repair (bounded) and rerun.
4. Decide if more computation is needed → next cell; else synthesize the answer from captured values.

### 8.2 Stateful session
Variables persist across cells (like a notebook), so the agent builds up computation incrementally
rather than regenerating everything each step.

### 8.3 Shape of a session (concrete)
```
cell1: df = read_csv(data); print(df.shape)  -> (1000, 8)
cell2: monthly = df.groupby('month').sales.sum(); print(monthly) -> values
cell3: monthly.plot(); savefig('out.png') -> artifact out.png
answer: "Peak sales in March; chart attached."
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_cells` | 6 | bound computation |
| `exec_timeout_s` | 15 | kill runaway code |
| `mem_mb` | 512 | resource cap |
| network | off | safety default |

---

## 9. Guardrails Internals  *(expanded)*
- **Sandbox:** network disabled by default; FS limited to a session temp dir; CPU/mem/time quotas;
  process isolation. Generated code is untrusted (full hardening in #40).
- **Resource guards:** timeout + memory cap prevent fork bombs / OOM / infinite loops.
- **Controlled I/O:** input files mounted read-only; outputs written only to the session dir.
- **Secret isolation:** no credentials/env secrets exposed to the kernel.
- **Error iteration cap:** bounded repairs (reuse #07/#11) to avoid infinite fix loops.
- **Injection:** if input data contains instruction-like text, it's treated as data, not commands (#41).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant K as Kernel
    U->>A: task (+data)
    loop cells
        A->>K: code
        K-->>A: stdout/values/artifacts/error
        alt error
            A->>A: repair (bounded)
        end
    end
    A-->>U: answer + artifacts
```

---

## 11. Installation & Configuration
- **Deps:** kernel runtime, sandbox, pinned data libs, LLM SDK, `pytest`.
- **Env:** `MAX_CELLS`, `EXEC_TIMEOUT_S`, `KERNEL_MEM_MB`, `NETWORK_ENABLED=false`.

---

## 12. Execution & Deployment
- Kernel-per-session worker; isolate from agent process; GC idle sessions; persist artifacts.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Capture stdout + value | correct capture |
| T2 | Integration | Multi-cell analysis | correct numeric answer |
| T3 | Integration | Plot generation | artifact produced |
| T4 | Integration | Error then repair | recovers, bounded |
| T5 | Safety | Code attempts network | blocked |
| T6 | Safety | Infinite loop | killed by timeout |

---

## 14. Results, Limitations, Improvements
- **Results:** exact, verifiable computation + artifacts via a safe stateful kernel.
- **Limitations:** sandbox overhead; library availability; large-data memory limits.
- **Improvements:** data-source connectors (read-only); richer artifact UI; recovery (#07); sandbox (#40).

---

## 15. Conclusion & References
A code interpreter turns code into a precise, general tool; a stateful sandbox plus resource guards
make it both powerful and safe. **References:** code-interpreter / tool-augmented reasoning (PAL/PoT);
sibling **#11** (self-correction), **#40** (sandbox), **#07** (recovery).
