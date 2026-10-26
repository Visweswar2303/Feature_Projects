# Role-Playing Crew

> **Category:** Multi-Agent Orchestration
> **Project #32** · Catalogue slug: `role-playing-crew`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **fixed-role pipeline crew** (CrewAI-style): a sequence of agents each with a defined role,
goal, and backstory — e.g. **Researcher → Analyst → Writer → Reviewer** — that pass a work artifact
down the line, with a review/rework loop. Unlike dynamic routing (#27/#30), the roles and order are
predetermined; the value is specialization + a quality gate.

### 1.2 Problem it solves
- Many deliverables follow a known assembly line (gather → analyze → draft → review).
- Fixed roles give predictable, auditable pipelines with clear ownership per stage.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Stage quality | each role's output meets its spec |
| Review effectiveness | reviewer catches defects, triggers rework |
| Bounded rework | rework loop capped |
| Artifact integrity | artifact passed intact + enriched each stage |

### 1.4 Main features & use cases
- Role definitions (role, goal, tools, output spec).
- Sequential task pipeline with artifact passing.
- Reviewer stage with accept/rework decision + rework loop.
- Per-role output validation.

Use cases: report/content production, research deliverables, code-review pipelines, structured analysis.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Define roles with goals, tools, output specs. |
| F2 | Execute roles in sequence, passing the artifact. |
| F3 | Validate each role's output against its spec. |
| F4 | Reviewer accepts or sends back for rework. |
| F5 | Bounded rework loop; finalize on accept. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Predictability | fixed, auditable pipeline. |
| N2 | Quality | validation + review gates. |
| N3 | Bounded | rework cap; no stalls. |
| N4 | Observability | per-stage artifact versions logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart LR
    T[Task] --> R1[Researcher]
    R1 --> R2[Analyst]
    R2 --> R3[Writer]
    R3 --> R4[Reviewer]
    R4 --> D{Accept?}
    D -->|no, rework| R3
    D -->|yes| OUT[Final deliverable]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `RoleAgent` | Execute one role on the artifact. | artifact | enriched artifact |
| `Pipeline` | Sequence roles; pass artifact. | roles | flow |
| `OutputValidator` | Check stage output spec. | output | ok? |
| `Reviewer` | Accept / request rework. | artifact | decision |
| `ArtifactStore` | Version artifact per stage. | artifact | versions |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Framework | CrewAI / LangGraph pipeline | role agents |
| Agents | #02/#08 per role | role tools |
| Store | artifact versioning | audit + rework |

---

## 6. State & Data Schema
```python
@dataclass
class RoleSpec:
    name: str
    goal: str
    tools: list[str]
    output_spec: dict

@dataclass
class CrewState:
    task: str
    artifact: dict           # grows each stage
    stage: int
    rework_count: int
    versions: list[dict]
    done: bool
```

---

## 7. Tool / API Documentation
```
run(task, roles: list[RoleSpec], max_rework=2) -> {deliverable, stage_versions}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Pipeline + rework loop
1. Each role runs in order, reading the current artifact and producing an enriched version
   (researcher adds sources, analyst adds findings, writer adds prose…).
2. Each stage output is validated against the role's output spec.
3. The reviewer evaluates the near-final artifact: **accept** → finalize; **rework** → send back to a
   specific upstream stage (usually the writer) with notes.
4. Rework loop bounded by `max_rework`; then accept-best or escalate.

### 8.2 Artifact passing
The artifact is a growing structured object; each stage appends/refines its section. Versions are
kept for audit and to support targeted rework.

### 8.3 Shape of a run (concrete)
```
task: "market brief on X"
researcher -> sources[] ; analyst -> findings[] ; writer -> draft
reviewer: "claim 3 unsupported" -> rework writer -> accept -> final brief
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_rework` | 2 | bound review loops |
| per-role step cap | per agent | bound each stage |
| rework target | writer (default) | where fixes usually go |

---

## 9. Guardrails Internals  *(expanded)*
- **Per-role output validation:** each stage must meet its spec (e.g., analyst must cite the
  researcher's sources) before passing downstream.
- **Reviewer/fact-check gate:** the review stage enforces quality — unsupported claims/plagiarism/
  citation gaps trigger rework (overlaps the debate critic #28).
- **Pipeline-stall guard:** a role that can't produce valid output after retries → escalate rather
  than loop; `max_rework` bounds review cycles.
- **Handback discipline:** rework returns to a *specific* stage with actionable notes, not a full restart.
- **Injection:** researched content is data, not instructions (#41).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant P as Pipeline
    participant W as Writer
    participant R as Reviewer
    U->>P: task
    P->>P: researcher -> analyst -> writer
    P->>R: review artifact
    alt rework
        R-->>W: notes
        W->>W: revise
    else accept
        R-->>U: final deliverable
    end
```

---

## 11. Installation & Configuration
- **Deps:** CrewAI/LangGraph, role agents, artifact store, `pytest`.
- **Env:** `MAX_REWORK`, per-role caps.

---

## 12. Execution & Deployment
- Run pipeline server-side; persist per-stage artifact versions; expose final deliverable.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Stage output validation | off-spec rejected |
| T2 | Integration | Clean pipeline | deliverable produced |
| T3 | Integration | Reviewer requests rework | writer revises, re-reviewed |
| T4 | Safety | Rework exceeds cap | escalate, no infinite loop |
| T5 | Quality | Unsupported claim | caught by reviewer |

---

## 14. Results, Limitations, Improvements
- **Results:** predictable, high-quality deliverables via specialized roles + a review gate.
- **Limitations:** rigid order; a weak stage bottlenecks quality; less adaptive than dynamic topologies.
- **Improvements:** parallel research sub-agents; debate-based review (#28); eval harness (#44); HITL review (#39).

---

## 15. Conclusion & References
A role-playing crew is a fixed assembly line with specialization and a review/rework gate — simple,
auditable, and effective for known deliverable shapes. **References:** CrewAI roles/tasks, agentic
workflows (reflection/tool-use); sibling **#27** (supervisor), **#28** (debate/critic), **#39** (HITL).
