# Swarm / Handoff Agents

> **Category:** Multi-Agent Orchestration
> **Project #30** · Catalogue slug: `swarm-handoff`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **decentralized** multi-agent system where **peer agents pass control to each other via
explicit handoffs** — no central supervisor. Whichever agent currently "holds" the conversation
decides to either handle the turn or **hand off** to a more suitable peer, carrying the shared
context along. This is the OpenAI-Swarm / handoff model.

### 1.2 Problem it solves
- A central supervisor (#27) is a bottleneck and a single point of failure.
- Some flows are more naturally modeled as "transfer to the right specialist" (like a call center).

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Correct routing via handoff | lands on the right agent ≥ 90% |
| No handoff loops | bounded handoffs; ping-pong detected |
| Context continuity | shared state survives handoffs |
| No context leakage | only authorized context transferred |

### 1.4 Main features & use cases
- Agents with handoff "tools" (transfer_to_X).
- Shared conversation state passed on handoff.
- Ownership tracking (who holds the turn).
- Handoff-loop + leakage guards.

Use cases: customer support routing, triage systems, capability-based delegation, assistants with specialists.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Each agent can handle a turn or hand off to a peer. |
| F2 | Handoff transfers ownership + shared context. |
| F3 | Track which agent currently owns the turn. |
| F4 | Terminate when the current owner completes the task. |
| F5 | Prevent handoff loops. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Decentralized | no central controller. |
| N2 | Bounded | handoff cap; loop detection. |
| N3 | Privacy | scoped context on transfer. |
| N4 | Observability | handoff chain traced. |

---

## 3. System Architecture & Design
```mermaid
flowchart LR
    U[User] --> A1[Agent: Triage]
    A1 -->|handoff| A2[Agent: Billing]
    A2 -->|handoff| A3[Agent: Tech]
    A3 -->|resolve| U
    A1 -. shared state .- A2
    A2 -. shared state .- A3
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Agent` | Handle turn or emit handoff. | turn, state | response / handoff |
| `HandoffTool` | Transfer ownership to a peer. | target | ownership change |
| `OwnershipTracker` | Track current holder. | handoffs | owner |
| `SharedContext` | Carry conversation state. | state | transferred state |
| `LoopGuard` | Detect/limit handoff cycles. | chain | stop? |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Agents | #02 agents + handoff tools | peers |
| State | shared conversation object | passed on handoff |
| Framework | OpenAI Swarm / LangGraph Swarm | handoff model |

---

## 6. State & Data Schema
```python
@dataclass
class SwarmState:
    messages: list[dict]       # shared conversation
    current_owner: str
    handoff_chain: list[str]
    context: dict              # scoped shared data
    done: bool
```
Handoff = a tool call: `transfer_to(agent_name)`.

---

## 7. Tool / API Documentation
```
run(user_input, agents, entry="triage", max_handoffs=6) -> {answer, handoff_chain}
```
Each agent exposes handoff tools to the peers it may transfer to.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Handoff loop
1. The entry agent owns the turn and runs its #02 loop over the shared messages.
2. If it decides a peer is better suited, it calls a **handoff tool** (`transfer_to(peer)`), which
   changes `current_owner` and passes the shared state.
3. The new owner continues from the same conversation state.
4. Loop until the current owner completes the task (no further handoff) or `max_handoffs`.

### 8.2 Decentralized routing
Routing is **emergent** — each agent locally decides to handle or transfer, based on its own
capabilities. There's no global router (contrast with supervisor #27).

### 8.3 Shape of a run (concrete)
```
user: "I was double-charged and the app crashes"
triage -> handoff billing (refund the charge) -> handoff tech (crash fix) -> resolve
handoff_chain: [triage, billing, tech]
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_handoffs` | 6 | bound transfers |
| ping-pong window | 2 | detect A↔B loops |
| context scope | task-only | limit transferred data |

---

## 9. Guardrails Internals  *(expanded)*
- **Handoff-loop guard:** `max_handoffs` cap + ping-pong detection (A→B→A→B) → break and resolve or escalate.
- **Context-leak-on-handoff:** only task-relevant, authorized context is transferred; sensitive data
  for one specialist isn't broadcast to all peers (scope the shared object).
- **Ownership integrity:** exactly one owner at a time; stale owners can't act after handing off.
- **Capability honesty:** an agent shouldn't accept a turn it can't handle nor refuse endlessly —
  handoff targets validated against declared capabilities.
- **Injection:** user/peer content treated as data; handoff decisions not hijackable by message text (#41).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant T as Triage
    participant B as Billing
    U->>T: request
    T->>T: handle or handoff?
    T->>B: transfer_to(billing) + shared state
    B->>B: resolve
    B-->>U: answer
    note over T,B: ownership moves; loop guard bounds transfers
```

---

## 11. Installation & Configuration
- **Deps:** swarm/handoff framework, #02 agents, `pytest`.
- **Env:** `MAX_HANDOFFS`, `ENTRY_AGENT`, `CONTEXT_SCOPE`.

---

## 12. Execution & Deployment
- Stateless per message with a persisted shared state keyed by conversation; trace handoff chains.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Handoff changes owner | ownership updated |
| T2 | Integration | Multi-specialist request | correct handoff chain, resolved |
| T3 | Safety | A↔B ping-pong | loop guard breaks it |
| T4 | Privacy | Sensitive context | scoped, not broadcast |
| T5 | Integration | Owner completes | terminates, no extra handoff |

---

## 14. Results, Limitations, Improvements
- **Results:** flexible decentralized routing with no central bottleneck; natural for triage flows.
- **Limitations:** emergent routing can loop or misroute; harder to reason about globally than #27.
- **Improvements:** capability registry for routing; hybrid supervisor+swarm; observability (#48); eval (#44).

---

## 15. Conclusion & References
Swarm/handoff replaces a central supervisor with peer-to-peer transfers, trading global control for
flexibility — bounded by loop and context-scope guards. **References:** OpenAI Swarm, LangGraph Swarm;
sibling **#27** (supervisor), **#29** (hierarchical), **#41** (injection), **#19** (shared state).
