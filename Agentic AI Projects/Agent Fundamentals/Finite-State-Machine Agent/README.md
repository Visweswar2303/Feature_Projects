# Finite-State-Machine Agent

> **Category:** Agent Fundamentals
> **Project #05** · Catalogue slug: `fsm-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Model the agent as an **explicit finite-state machine / graph** (LangGraph-style): named **nodes**
(steps), **edges** (transitions), **conditional routing**, a shared **state object** updated by a
reducer, and **checkpointing** at each node. This replaces the implicit control flow of #01/#02
with a deterministic, inspectable, resumable graph.

### 1.2 Problem it solves
- Implicit loops are hard to reason about, test, and resume after failure.
- A graph makes control flow explicit: you can see every state, transition, and branch.
- Checkpointing enables pause/resume, human-in-the-loop, and crash recovery.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Determinism | same input + state → same transition |
| Resumability | resume from any checkpoint with identical outcome |
| Inspectability | full state visible at every node |
| No illegal transitions | 100% of transitions validated against the graph |

### 1.4 Main features & use cases
- Node/edge graph definition with conditional edges.
- Typed shared state + reducer (how each node merges its output).
- Checkpoint after each node (durable).
- Human-in-the-loop interrupt points (foundation for #32/#39).

Use cases: any agent needing reliability, auditability, resume, or approval gates — the production default.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Define nodes as functions `state -> partial_state`. |
| F2 | Define edges, including conditional edges (`state -> next_node`). |
| F3 | Maintain a typed shared state with a reducer per field. |
| F4 | Checkpoint state after each node. |
| F5 | Support `END` and interrupt nodes. |
| F6 | Validate that every emitted transition is a declared edge. |
| F7 | Resume a run from a stored checkpoint. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Determinism | Pure node functions where possible. |
| N2 | Durability | Checkpoints survive crashes. |
| N3 | Observability | Transition log + state diffs. |
| N4 | Safety | Illegal transition blocked; state schema validated. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    START([START]) --> N1[Node: plan]
    N1 --> C{conditional edge}
    C -->|needs tool| N2[Node: act]
    C -->|ready| N4[Node: answer]
    N2 --> N3[Node: observe]
    N3 --> C
    N4 --> E([END])
    N2 -. checkpoint .-> CK[(Checkpointer)]
    N3 -. checkpoint .-> CK
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `GraphBuilder` | Register nodes, edges, conditional edges, entry/exit. | definitions | compiled graph |
| `StateSchema` | Typed state + per-field reducers. | — | state type |
| `Runner` | Execute nodes, apply reducer, route next. | initial state | final state |
| `Router` | Evaluate conditional edges. | state | next node |
| `Checkpointer` | Persist/restore state per node. | state | checkpoint id |
| `TransitionValidator` | Ensure next node is a declared edge. | current, next | ok/err |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Framework | LangGraph (or custom graph runtime) | this project *introduces* the framework |
| State | `TypedDict`/`pydantic` + reducers | merge semantics |
| Checkpoint store | SQLite / Postgres / Redis | durable resume |
| LLM | tool-calling chat model | inside nodes |

---

## 6. State & Data Schema
```python
class AgentState(TypedDict):
    question: str
    plan: list[str]
    scratchpad: Annotated[list[str], add]   # reducer: append
    tool_results: Annotated[list[dict], add]
    answer: str | None
    step: int
```
Checkpoint table: `checkpoints(thread_id, node, state JSON, parent_id, ts)`.

---

## 7. Tool / API Documentation
```
compile(graph_def) -> CompiledGraph
run(thread_id, initial_state) -> final_state
resume(thread_id) -> final_state
```
Nodes expose `node(state) -> partial_state`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
1. Start at entry node with initial state.
2. Execute node fn → partial state → **reducer merges** into shared state.
3. Checkpoint the new state.
4. Evaluate outgoing edge (static or conditional) → next node.
5. Validate transition is declared.
6. Repeat until `END` (or interrupt).

### 8.2 State shape & reducers
Each field declares how node outputs merge: `scratchpad` appends, `answer` overwrites, `step`
increments. The reducer is what makes graph state composable and resumable.

### 8.3 Shape of one transition (concrete)
```
node=plan: state.plan=["search", "compute"], step=1  -> checkpoint#1
router: plan non-empty -> next=act
node=act: tool_results+=[{...}], step=2 -> checkpoint#2
router: more plan steps -> act ... -> answer -> END
```

### 8.4 Interrupts
An interrupt node halts execution and persists state; an external caller resumes (basis for HITL #39).

### 8.5 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `recursion_limit` | 25 nodes | guard against cycles |
| checkpoint `mode` | every node | finest-grain resume |
| conditional edge fns | pure | determinism |

---

## 9. Guardrails Internals  *(expanded)*
- **State-schema validation:** every node output validated against the state type before merge.
- **Illegal-transition block:** router may only return a node connected by a declared edge.
- **Cycle guard:** `recursion_limit` stops runaway graphs.
- **Checkpoint integrity:** state serialized/validated; corrupt checkpoint refuses resume.
- **Interrupt gate:** risky nodes gated behind an interrupt (→ #39).
- **Failure handling:** node exception → checkpoint preserved → retriable from last good node.

```mermaid
flowchart TD
    N[node output] --> V{schema valid?}
    V -->|no| ERR[reject + keep last checkpoint]
    V -->|yes| MERGE[reducer merge]
    MERGE --> R{declared edge?}
    R -->|no| ERR2[illegal transition]
    R -->|yes| CK[checkpoint + go]
```

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant C as Caller
    participant R as Runner
    participant N as Node
    participant K as Checkpointer
    C->>R: run(thread, state)
    loop until END/interrupt
        R->>N: node(state)
        N-->>R: partial state
        R->>R: reducer merge + validate
        R->>K: checkpoint
        R->>R: route next (validate edge)
    end
    R-->>C: final state
```

---

## 11. Installation & Configuration
- **Deps:** LangGraph (or custom runtime), checkpoint store, LLM SDK, `pytest`.
- **Env:** `CHECKPOINT_DB_URL`, `RECURSION_LIMIT`.

---

## 12. Execution & Deployment
- Compile graph at startup; run per `thread_id`.
- Durable checkpointer enables resume/HITL in production.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Reducer merges append field | correct accumulation |
| T2 | Unit | Illegal transition requested | blocked |
| T3 | Integration | Full graph run | reaches END with correct state |
| T4 | Integration | Kill mid-run, resume | identical final state |
| T5 | Integration | Cycle exceeds recursion limit | guarded stop |
| T6 | Integration | Interrupt node | halts + resumes on signal |

---

## 14. Results, Limitations, Improvements
- **Results:** deterministic, resumable, inspectable agent control flow.
- **Limitations:** graph authoring overhead; state-schema discipline required.
- **Improvements:** HITL interrupts (#39), checkpoint/recovery system (#49), hierarchical graphs (#29).

---

## 15. Conclusion & References
An explicit state machine turns the agent loop into a durable, auditable graph — the backbone for
reliability, resume, and human oversight. **References:** LangGraph docs; state-machine agent
patterns; sibling **#39** (HITL), **#49** (recovery), **#29** (hierarchical teams).
