# LangGraph State Machine Agent

> **Category:** Agents & LangGraph · **Project #28** · slug `ag-langgraph-core`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A reference LangGraph app showing **stateful agents as graphs** — nodes, edges, conditional routing, shared state, checkpointing, and human-in-the-loop interrupts.
**Problem:** linear chains can't express cycles, branching, retries, or durable state; LangGraph models agents as state machines. **Objectives:** demonstrate robust, resumable, controllable agent graphs.
**Use cases:** foundation for #29–#34 and multi-agent (#35–38); durable workflows.

## 2. Requirements
**Functional:** typed graph state; nodes (LLM/tool/logic); conditional edges; checkpointing (resume); interrupts (human approval). **Non-functional:** deterministic transitions, durable state, observability.

## 3. Architecture
```mermaid
flowchart TD
    START([Start]) --> N1[Node: plan]
    N1 --> C{Condition}
    C -->|needs tool| N2[Node: tool]
    C -->|done| N4[Node: finalize]
    N2 --> N3[Node: observe/update state]
    N3 --> C
    N4 --> END([End])
    N1 -. checkpoint .- CP[(State store)]
    C -. interrupt .- HITL[Human approval]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| State schema | typed shared state (messages, scratchpad, flags) |
| Nodes | units of work (LLM, tool, logic) |
| Edges/router | conditional transitions |
| Checkpointer | persist state per step; resume |
| Interrupt handler | pause for human input/approval |

## 5. Tech Stack
LangGraph (StateGraph, conditional edges, checkpointer, interrupts) · an LLM · state store.

## 6. Data & Schema
```mermaid
erDiagram
    GRAPH_RUN ||--o{ CHECKPOINT : has
    GRAPH_RUN { uuid id PK; string graph; jsonb final_state; string status }
    CHECKPOINT { uuid id PK; uuid run_id FK; int step; jsonb state; string node }
```

## 7. API
`POST /run {graph, input}` → `{run_id, state, status}` · `POST /resume {run_id, human_input}` · `GET /state/{run_id}`.

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval is **a node** in the graph with conditional entry — the router decides whether to retrieve based on state. Demonstrates conditional/adaptive retrieval within a state machine.
| Technique | Role |
|-----------|------|
| Conditional retrieval node | retrieve only when the router says so |
| State-carried context | retrieved docs stored in graph state for later nodes |
### 8.2 Shape (state excerpt)
```jsonc
{ "messages":[...], "retrieved":[{"chunk_id":"c1","content":"..."}], "need_retrieval":false }
```
### 8.3 Ablation
always-retrieve node vs conditional retrieval; checkpoint overhead.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    IN[Input] --> G1[State-schema validation]
    G1 --> GRAPH[Graph execution]
    GRAPH --> G2[Transition guard - only valid edges]
    G2 --> G3[Step/cycle budget - prevent infinite loops]
    G3 --> G4[Human-in-the-loop interrupt on risky nodes]
    G4 --> OUT[Output]
```
| Guardrail | Mechanism |
|-----------|-----------|
| State validation | typed schema; reject malformed state writes |
| Transition guard | only defined edges fire; no illegal jumps |
| Cycle/step budget | bound loops (critical for graphs with cycles) |
| HITL interrupt | pause before risky nodes for approval |
| Checkpoint integrity | durable, resumable, auditable state |

**Failure handling:** budget hit → terminate to a safe final node; invalid state → reject + checkpoint for inspection.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant G as Graph
    participant CP as Checkpointer
    U->>G: run(input)
    loop steps
      G->>CP: save state
      alt interrupt
        G-->>U: await human input
        U->>G: resume(input)
      end
    end
    G-->>U: final state
```

## 10b. Backend Design
Graph runtime with a checkpointer (DB); interrupts expose resume endpoints; every step persisted for resumability + audit; transition guards enforce the state machine.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Graph visualizer | nodes/edges, current node highlighted |
| State inspector | live graph state per step |
| Approval panel | handle interrupts (approve/edit/reject) |
| Resume control | continue paused runs |

State: Running→(Interrupted→Resumed)→Done.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `STATE_STORE_URL`, `MAX_STEPS`. Checkpointer persistence for resume.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | branching input | router takes correct edge |
| T2 | cyclic task | cycle budget prevents infinite loop |
| T3 | risky node | interrupt → human approval |
| T4 | crash mid-run | resume from checkpoint |
| T5 | conditional retrieval | retrieves only when needed |
| T6 | invalid state write | rejected |

## 14. Results, Limitations, Improvements
**Results:** robust, resumable, controllable agent graphs. **Limitations:** design complexity; checkpoint storage; debugging cycles. **Improvements:** used by CRAG (#29), Self-RAG (#30), plan-execute (#31), HITL (#32), multi-agent (#35–38).

## 15. Conclusion & References
A LangGraph reference: stateful, checkpointed, interruptible agents with transition + cycle guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: foundation for #29–#34, #35–38.
