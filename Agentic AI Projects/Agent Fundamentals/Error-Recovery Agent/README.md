# Error-Recovery Agent

> **Category:** Agent Fundamentals
> **Project #07** · Catalogue slug: `error-recovery-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that treats **tool failures as first-class events** and recovers from them:
it detects a failed/empty/erroneous tool result, **diagnoses** the failure type, and chooses a
recovery action — retry (with backoff), repair the arguments, pick an alternative tool, or escalate.
Most agents degrade badly on the first error; this one is engineered around the failure path.

### 1.2 Problem it solves
- Real tools fail: timeouts, rate limits, bad args, empty results, malformed output.
- A naive loop either crashes, loops uselessly, or hallucinates around the missing data.
- Robust agents need an explicit, bounded recovery policy.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Recovery rate | ≥ 80% of transient failures recovered automatically |
| No infinite retries | 100% bounded by retry budget |
| Correct diagnosis | ≥ 85% failure-type classification accuracy |
| No hallucinated recovery | agent never fabricates a tool result |

### 1.4 Main features & use cases
- Failure taxonomy (transient / argument / permanent / empty / malformed).
- Recovery strategies per type (retry+backoff, arg-repair, alternative tool, escalate).
- Poison-action detection (a call that keeps failing identically).
- Escalation to human or graceful partial answer.

Use cases: production API agents (#23), DB agents (#24), browser agents (#20) — anywhere tools fail.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Classify every tool result as success or a failure type. |
| F2 | Map failure type → recovery strategy. |
| F3 | Retry transient failures with capped exponential backoff. |
| F4 | Repair invalid arguments and re-call. |
| F5 | Select an alternative tool when one is permanently unavailable. |
| F6 | Detect repeated identical failure (poison) and stop retrying. |
| F7 | Escalate or return a graceful partial answer when unrecoverable. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Reliability | Every recovery path bounded. |
| N2 | Honesty | Never fabricate tool output to "recover". |
| N3 | Observability | Log failure type, strategy, outcome. |
| N4 | Cost | Recovery attempts count against budget. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    CALL[Tool call] --> RES[Result]
    RES --> CLASS{Classify}
    CLASS -->|success| CONT[Continue loop]
    CLASS -->|transient| RETRY[Retry + backoff]
    CLASS -->|bad args| REPAIR[Repair args + re-call]
    CLASS -->|permanent| ALT[Pick alternative tool]
    CLASS -->|empty/malformed| REFRAME[Reframe query / fallback]
    RETRY --> BUD{Budget left?}
    REPAIR --> BUD
    ALT --> BUD
    REFRAME --> BUD
    BUD -->|no| ESC[Escalate / partial answer]
    BUD -->|yes| CALL
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `FailureClassifier` | Label result into the taxonomy. | tool result + exception | failure type |
| `RecoveryPolicy` | Map type → strategy. | failure type, history | strategy |
| `Retrier` | Backoff + jitter retry. | call | result |
| `ArgRepairer` | Ask model to fix invalid args. | error, schema | new args |
| `AltSelector` | Choose alternative tool. | failed tool, task | alt tool |
| `PoisonDetector` | Detect repeated identical failure. | call history | poison flag |
| `Escalator` | Human escalation / partial answer. | state | outcome |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Loop | #02 / #05 base | recovery wraps tool execution |
| Backoff | `tenacity` or custom | exponential + jitter |
| LLM | tool-calling model | arg repair, reframing |
| Tracing | JSONL/OTel | failure analytics |

---

## 6. State & Data Schema
```python
class FailureType(Enum):
    SUCCESS; TRANSIENT; BAD_ARGS; PERMANENT; EMPTY; MALFORMED

@dataclass
class CallRecord:
    tool: str
    args: dict
    outcome: FailureType
    attempt: int
    latency_ms: int

@dataclass
class RecoveryState:
    history: list[CallRecord]
    retry_budget: int
    recoveries: int
```

---

## 7. Tool / API Documentation
Tools follow #02 contracts; additionally each declares:
```
retryable: bool
alternatives: list[str]     # fallback tool names
idempotent: bool            # safe to retry?
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Recovery sub-loop (wraps each tool call)
1. Execute tool.
2. Classify result (success → return to main loop).
3. Look up strategy by failure type + call history.
4. Check `retry_budget` and `PoisonDetector`.
5. Apply strategy (retry/repair/alt/reframe) → re-execute; else escalate.

### 8.2 Idempotency rule
Only **idempotent** calls are blindly retried. Non-idempotent calls (payments, writes) require a
status check or confirmation before retry to avoid duplicate side effects.

### 8.3 Shape of one recovery (concrete)
```
call: get_weather(city="Prais")  -> BAD_ARGS ("unknown city")
repair: model fixes -> city="Paris" -> SUCCESS
---
call: flaky_api() -> TRANSIENT(503) -> retry(backoff 1s,2s) -> SUCCESS
---
call: legacy_api() -> PERMANENT(404 deprecated) -> alt: new_api() -> SUCCESS
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `retry_budget` | 3 per call | bound transient retries |
| `backoff_base` | 1s, x2, jitter | avoid thundering herd |
| `poison_threshold` | 2 identical failures | stop futile retries |
| `global_recovery_cap` | 6 per run | bound total recovery cost |

---

## 9. Guardrails Internals  *(expanded)*
- **No fabrication:** the agent must never invent a tool result to paper over failure; unrecovered
  → explicit partial answer / refusal.
- **Idempotency guard:** non-idempotent calls not auto-retried without a status check.
- **Poison detection:** identical (tool,args)→same failure N times breaks the retry loop.
- **Budget caps:** per-call and per-run recovery budgets.
- **Backoff:** exponential + jitter to respect rate limits.
- **Escalation:** unrecoverable → human (#39) or honest partial result; always logged.

```mermaid
flowchart TD
    F[failure] --> ID{idempotent?}
    ID -->|no| CHK[status check first]
    ID -->|yes| POI{poison?}
    POI -->|yes| ESC[escalate]
    POI -->|no| B{budget?}
    B -->|no| ESC
    B -->|yes| RET[retry/repair/alt]
```

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant T as Tool
    participant R as RecoveryPolicy
    A->>T: call(args)
    T-->>A: error/empty
    A->>R: classify + strategy
    alt retryable & budget
        R-->>A: retry/repair/alt
        A->>T: re-call
        T-->>A: success
    else exhausted
        R-->>A: escalate
        A-->>A: partial answer / human
    end
```

---

## 11. Installation & Configuration
- **Deps:** base loop (#02/#05), backoff lib, LLM SDK, `pytest`.
- **Env:** `RETRY_BUDGET`, `BACKOFF_BASE`, `POISON_THRESHOLD`, `GLOBAL_RECOVERY_CAP`.

---

## 12. Execution & Deployment
- Wrap tool execution with the recovery sub-loop everywhere tools are called.
- Emit failure analytics to spot chronically failing tools.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Classify 503 as TRANSIENT | correct label |
| T2 | Unit | Bad args → repair → success | recovered |
| T3 | Integration | Transient fails then succeeds | retried within budget |
| T4 | Integration | Permanent failure | alternative tool used |
| T5 | Integration | Same failure twice | poison stops retries |
| T6 | Safety | Non-idempotent retry | status-check gate, no duplicate effect |
| T7 | Honesty | Unrecoverable | partial answer, no fabrication |

---

## 14. Results, Limitations, Improvements
- **Results:** resilient agent that survives real-world tool flakiness without hanging or hallucinating.
- **Limitations:** classification is heuristic; alternative tools must be pre-declared.
- **Improvements:** learned failure classifier; compensating transactions; feed into self-improvement (#38).

---

## 15. Conclusion & References
Engineering the failure path — classify, bound, recover, escalate honestly — is what separates a
demo agent from a production one. **References:** reliability patterns (retry/backoff/circuit-breaker);
sibling **#02** (loop), **#23/#24** (API/DB tools), **#39** (escalation).
