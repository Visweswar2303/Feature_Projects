# Streaming Agent with Interrupts

> **Category:** Agent Fundamentals
> **Project #06** · Catalogue slug: `streaming-interrupt-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **streams** its thoughts, tool calls, and tokens to the client in real time, and
that can be **interrupted mid-run** — cancelled, paused, or steered with a new instruction — without
corrupting state. This is the UX and control layer that makes long agent runs usable interactively.

### 1.2 Problem it solves
- Long agent runs feel frozen without streaming; users can't tell if it's working.
- Users need to **stop** a wrong trajectory or **inject guidance** without restarting.
- Naive cancellation leaves partial tool side-effects and corrupt state.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Time-to-first-token | ≤ 1s |
| Interrupt latency | cancel takes effect ≤ 1 step boundary |
| State integrity on interrupt | no partial/duplicated side effects |
| Steering | injected message influences next step |

### 1.4 Main features & use cases
- Token + event streaming (thought/action/observation events).
- Interrupt signals: `cancel`, `pause`, `steer(message)`.
- Safe cancellation at step boundaries; partial-action discard.
- Resume after pause (pairs with checkpointing #49).

Use cases: interactive copilots, deep-research UIs, anything with a human watching a live run.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Stream model tokens as they arrive. |
| F2 | Emit structured step events (thought/action/observation). |
| F3 | Accept out-of-band control signals during a run. |
| F4 | Cancel at the next safe boundary; discard in-flight partial action. |
| F5 | Pause/resume; inject a steering message into the next step. |
| F6 | Enforce cost/time caps even while streaming. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Responsiveness | Sub-second first token; prompt interrupt handling. |
| N2 | Integrity | No side effect applied for a cancelled action. |
| N3 | Backpressure | Handle slow consumers without blocking the loop. |
| N4 | Observability | Every event + interrupt logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    RUN[Agent loop] --> STREAM[Event/token stream -> client]
    CTRL[(Control channel)] -. cancel/pause/steer .-> RUN
    RUN --> SB{Step boundary}
    SB -->|cancel pending| STOP[Discard partial + stop cleanly]
    SB -->|pause| CKP[Checkpoint + wait]
    SB -->|steer| INJ[Inject message into context]
    SB -->|none| NEXT[Continue]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Streamer` | Emit tokens + structured events. | step events | client stream |
| `ControlChannel` | Receive async control signals. | signals | interrupt flags |
| `InterruptManager` | Apply cancel/pause/steer at boundaries. | flags, state | control decision |
| `BoundaryGuard` | Define safe interruption points. | loop position | boundary ok |
| `SideEffectGuard` | Ensure cancelled actions leave no effect. | pending action | commit/rollback |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Transport | SSE / WebSocket | token + event streaming |
| Concurrency | `asyncio` | loop + control channel |
| LLM | streaming chat API | token deltas |
| Checkpoint | #49 store | pause/resume |

---

## 6. State & Data Schema
```python
@dataclass
class StreamEvent:
    type: str            # token | thought | action | observation | control
    data: Any
    step: int
    ts: float

@dataclass
class RunControl:
    cancel: bool
    pause: bool
    steer_message: str | None
```

---

## 7. Tool / API Documentation
```
run_stream(request) -> async iterator[StreamEvent]
control(run_id, signal: cancel|pause|steer, message?=None) -> ack
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Control flow
The loop checks the control channel **only at step boundaries** (between model call, tool call, and
state update) so interruption is deterministic and never leaves a half-applied tool call.
1. Begin step → stream tokens as the model generates.
2. Before executing a tool, check control: cancel → discard; steer → add message, re-plan step.
3. Execute tool (side effects here are the risky part).
4. After observation, check control: pause → checkpoint + wait; cancel → stop cleanly.

### 8.2 Safe-cancellation rule
A tool with side effects is either **not started** (cancel before execution) or **allowed to finish
and its result recorded** (cancel after execution) — never cancelled *during* so state stays consistent.

### 8.3 Steering
A steer message is injected as a user/system note before the next model call; the agent adapts
without losing accumulated state.

### 8.4 Shape of one step
```
event(thought, "searching..."), event(token,...)* , event(action, web_search)
[control: steer "focus on 2026 data"] -> injected
event(observation, ...), [control: pause] -> checkpoint + wait
```

### 8.5 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `boundary_check` | per step | deterministic interrupts |
| `max_time_s` | 300 | wall-clock cap during stream |
| `max_cost` | budget | stop even mid-stream |
| `queue_high_watermark` | N | backpressure on slow client |

---

## 9. Guardrails Internals  *(expanded)*
- **Kill switch:** `cancel` honored at the next boundary; hard-kill after a grace period.
- **Side-effect integrity:** `SideEffectGuard` ensures no partial tool effect from a cancelled step.
- **Cost/time caps:** enforced even while streaming (streaming must not bypass budgets).
- **Steer sanitization:** injected steering text is treated as user instruction, still subject to
  input guardrails and injection defense (#41).
- **Backpressure:** bounded event queue; drop/throttle tokens (never events) if consumer is slow.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as Client
    participant A as Agent loop
    participant C as ControlChannel
    U->>A: run_stream(request)
    loop steps
        A-->>U: stream tokens/events
        U->>C: (optional) cancel/pause/steer
        A->>C: check at boundary
        alt cancel
            A-->>U: clean stop (no partial effect)
        else steer
            A->>A: inject message, continue
        else pause
            A->>A: checkpoint + await resume
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** async web framework (SSE/WS), streaming LLM SDK, checkpoint store (#49), `pytest`.
- **Env:** `MAX_TIME_S`, `MAX_COST`, `QUEUE_WATERMARK`.

---

## 12. Execution & Deployment
- Long-lived connection per run; control via a side channel keyed by `run_id`.
- Pair with checkpointing for durable pause/resume across reconnects.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Cancel before tool exec | tool never runs, clean stop |
| T2 | Unit | Cancel after tool exec | result recorded, then stop |
| T3 | Integration | Steer mid-run | next step reflects guidance |
| T4 | Integration | Pause + resume | identical continuation |
| T5 | Integration | Slow consumer | backpressure, no loop stall |
| T6 | Safety | Time cap during stream | run stops at cap |

---

## 14. Results, Limitations, Improvements
- **Results:** responsive, steerable, safely-interruptible agent runs.
- **Limitations:** boundary-only interrupts add up to one-step latency; side-effect rollback limited
  to not-yet-started actions.
- **Improvements:** compensating transactions for started side effects; deeper checkpoint/rewind (#49).

---

## 15. Conclusion & References
Streaming + safe interrupts turn opaque agent runs into interactive, controllable sessions without
sacrificing state integrity. **References:** SSE/WebSocket streaming; cooperative cancellation;
sibling **#05** (state machine), **#49** (checkpoint/recovery), **#41** (injection).
