# Goal-Pursuing Monitor Agent

> **Category:** Autonomous and Long-Horizon
> **Project #37** · Catalogue slug: `monitor-and-act-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **continuously watches a system, metric, or feed** and **takes corrective action
when conditions are met** — an observe → evaluate → act/alert loop. Examples: watch error rates and
restart a service, watch a price and place an order, watch a feed and notify. The research focus is
**reliable condition evaluation with damping** so it acts decisively but not twitchily.

### 1.2 Problem it solves
- Many ops/automation needs are "watch X, do Y when Z" — too tedious/slow for humans.
- Naive monitors over-react (flapping) or under-react (missed thresholds).

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Detection | true conditions detected ≥ 95% |
| Low false-action | false-positive actions minimized (hysteresis) |
| Timely action | act within an SLA of condition onset |
| Safe action | corrective actions gated by impact |

### 1.4 Main features & use cases
- Observers (poll/subscribe to metrics/logs/feeds).
- Condition evaluator (rules + optional LLM judgment).
- Action/alert with hysteresis + escalation.
- State memory (what's already been acted on).

Use cases: SRE auto-remediation, trading/price alerts, content/feed monitoring, SLA watchdogs.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Observe a source (poll/subscribe). |
| F2 | Evaluate conditions against current + recent state. |
| F3 | Act or alert when a condition holds (with damping). |
| F4 | Track acted-on state to avoid repeats. |
| F5 | Escalate if action doesn't resolve the condition. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Stability | hysteresis prevents flapping. |
| N2 | Safety | corrective actions impact-gated. |
| N3 | Liveness | heartbeat; survives restarts. |
| N4 | Observability | observations + decisions logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    SRC[(Source: metrics/logs/feed)] --> OBS[Observe]
    OBS --> EVAL[Evaluate condition + recent window]
    EVAL --> HYST{Condition holds past hysteresis?}
    HYST -->|no| OBS
    HYST -->|yes| ACTED{Already acted?}
    ACTED -->|yes| OBS
    ACTED -->|no| ACT[Act / alert - impact-gated]
    ACT --> VERIFY[Verify resolution]
    VERIFY -->|resolved| OBS
    VERIFY -->|not| ESC[Escalate]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Observer` | Pull/subscribe to source. | source | samples |
| `ConditionEvaluator` | Rules + LLM judgment + window. | samples | condition state |
| `Hysteresis` | Debounce flapping. | condition history | stable signal |
| `Actuator` | Execute corrective action/alert. | signal | action result |
| `StateMemory` | Track acted-on conditions. | actions | state |
| `Escalator` | Escalate unresolved. | verify | escalation |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Monitoring | metrics/log/feed clients | observation |
| Evaluator | rules + optional LLM | condition logic |
| Action | tools (#02) / webhooks | remediation |
| Runtime | daemon (#35) | always-on |

---

## 6. State & Data Schema
```python
@dataclass
class Condition:
    name: str
    predicate: str
    window_s: int
    hysteresis: int          # consecutive confirmations
    severity: str

@dataclass
class MonitorState:
    samples: list[dict]      # recent window
    active_conditions: dict[str, int]  # name -> consecutive hits
    acted: dict[str, datetime]
```

---

## 7. Tool / API Documentation
```
watch(source, conditions, actions) -> runs monitor loop
status() -> active conditions + recent actions
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Observe-evaluate-act loop
1. **Observe** the source on a schedule / subscription; keep a recent window.
2. **Evaluate** each condition over the window (rule threshold and/or LLM judgment for fuzzy signals).
3. **Hysteresis:** require the condition to hold for N consecutive checks before acting (debounce).
4. If not already acted → **act/alert** (impact-gated); record in `acted`.
5. **Verify** resolution; if unresolved after action → **escalate**.
6. Clear `acted` when the condition clears (so it can fire again next time).

### 8.2 Hysteresis (anti-flapping)
A metric bouncing around a threshold would cause repeated act/revert without damping. Requiring N
consecutive confirmations (and a separate clear threshold) prevents oscillation.

### 8.3 Shape of one cycle (concrete)
```
observe error_rate: 2%,6%,7%,8% (window) ; threshold 5%, hysteresis 3
3 consecutive >5% -> act: scale up / restart ; verify error_rate<5% -> resolved
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| poll interval | per source | freshness vs cost |
| `hysteresis` | 3 | anti-flap |
| clear threshold | < act threshold | avoid oscillation |
| action rate cap | per window | limit impact |

---

## 9. Guardrails Internals  *(expanded)*
- **Action-threshold + hysteresis guard:** no action until a condition is confirmed stable — prevents
  twitchy over-reaction to noise.
- **Impact gating:** high-impact corrective actions (restart prod, place large order) require
  confirmation or are capped (→ #39); low-impact alerts flow freely.
- **False-positive damping:** debounce + a minimum severity threshold reduce spurious actions.
- **Idempotency / acted-state:** don't re-act on a condition already being handled.
- **Escalation policy:** repeated failure to resolve → escalate to a human (don't keep hammering).
- **Rate cap:** bound actions per window to limit blast radius of a misfiring monitor.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant S as Source
    participant M as Monitor
    participant A as Actuator
    loop forever
        S-->>M: samples
        M->>M: evaluate + hysteresis
        alt condition stable & not acted
            M->>A: corrective action (gated)
            A-->>M: result
            M->>M: verify / escalate
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** monitoring clients, action tools, daemon runtime (#35), `pytest`.
- **Env:** `POLL_INTERVAL`, `CONDITIONS`, `HYSTERESIS`, `ACTION_RATE_CAP`, `ESCALATION_TARGET`.

---

## 12. Execution & Deployment
- Run as a durable daemon (#35); persist monitor state; alert on heartbeat miss.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Condition over window | correct evaluation |
| T2 | Unit | Flapping metric | hysteresis suppresses action |
| T3 | Integration | Sustained breach | acts once, verifies |
| T4 | Safety | High-impact action | gated/confirmed |
| T5 | Integration | Action doesn't resolve | escalates |
| T6 | Safety | Misfire storm | rate cap limits actions |

---

## 14. Results, Limitations, Improvements
- **Results:** reliable watch-and-act automation that's decisive but not flappy, with safe action gating.
- **Limitations:** condition tuning is tricky; LLM judgment adds latency/cost; action safety is critical.
- **Improvements:** anomaly detection (learned baselines); predictive action; checkpoint/recovery (#49); observability (#48).

---

## 15. Conclusion & References
A monitor agent is an observe→evaluate→act loop whose quality lives in its damping (hysteresis) and
action gating — decisive on real conditions, quiet on noise. **References:** control loops, SRE
auto-remediation, alerting with hysteresis; sibling **#35** (daemon), **#39** (HITL), **#49** (recovery).
