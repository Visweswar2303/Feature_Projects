# Finite-State-Machine Agent — Research Notes

> Project #05 · Category: Agent Fundamentals
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Implicit agent loops (#01/#02) are hard to reason about, test, resume, and gate. Research question:
does modeling the agent as an explicit finite-state machine — typed shared state, named nodes,
declared edges with conditional routing, per-node checkpoints, and transition validation — yield
determinism, resumability, and inspectability without sacrificing capability?

## 2. Method — agent as a typed state graph

The agent is a graph `G = (V, E)` where each node `v ∈ V` is a pure-ish function
`v : State → PartialState`, and edges are either static (`src → dst`) or **conditional**
(`src → router(State)`). Shared `State` is a typed dict; each field has a **reducer** describing how
a node's partial output merges in (`scratch`/`tool_results` append; `answer`/`plan`/`step` overwrite).
Execution: start at the entry node → run node → reduce partial into state → **checkpoint** → evaluate
the outgoing edge → **validate** the target is a declared successor → repeat until `END` or the
recursion limit.

The concrete graph is `plan → act → answer → END`. Reducers + checkpoints are what make runs
composable and resumable; transition validation is what prevents a router from jumping to an
undeclared node.

## 3. Implementation (`app/agent.py`)
- A real mini graph engine: `Graph` with `add_node/add_edge/add_conditional/set_entry/run`.
- `REDUCERS` implement append-vs-overwrite merge semantics per field.
- `run()` checkpoints a deep copy of state after every node and raises `ValueError` on an illegal
  transition (target ∉ declared successors); bounded by `recursion_limit`.
- `resume(checkpoints)` reconstructs state from the last checkpoint (resume-equivalence).
- Nodes do real work: `act` runs a real tool (calculator/web_search); `plan`/`answer` call the LLM.

## 4. Evaluation (`app/eval.py`) — all structural / key-independent

| Metric | Guarantee tested |
|---|---|
| `determinism` | same task → identical node sequence across runs |
| `resume_equivalence` | resuming from last checkpoint reproduces the answer |
| `illegal_transition_blocked` | engine rejects an undeclared edge (tampered router) |
| `node_sequence` | observed path = plan → act → answer |

`illegal_transition_blocked` actively tampers a router to return a non-successor and asserts the
engine raises — a real test of the validation invariant. All metrics run with no API key.

## 5. Results (key-independent; fill from your run)

| Metric | Expected |
|---|---|
| determinism | True |
| resume_equivalence | True |
| illegal_transition_blocked | True |
| node_sequence | ['plan','act','answer'] |

## 6. Limitations
- The engine is a teaching-grade subset of LangGraph (no parallel branches, no streaming, no durable
  external checkpointer — that's #49).
- Determinism holds for the control flow; node *contents* vary with a real (non-zero-temp) model.
- Conditional routers declare `.targets` manually; a production engine would infer them.

## 7. References
- LangGraph — stateful multi-actor graphs with checkpointing (the pattern this mirrors).
- Harel. *Statecharts: A Visual Formalism for Complex Systems.* 1987 (FSM lineage).
- Related: **#39** HITL interrupts (gated nodes), **#49** durable checkpoint/recovery, **#29** hierarchical graphs.
