# API-Orchestration Agent

> **Category:** Tool and Environment Use
> **Project #23** · Catalogue slug: `api-orchestration-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **chains multiple real REST/GraphQL APIs** to fulfill a request — reading an API
spec (OpenAPI), sequencing calls, **threading outputs of one call into the inputs of the next**,
handling auth, pagination, rate limits, and errors. It's the "integration glue" agent.

### 1.2 Problem it solves
- Real tasks span several services ("find the customer, get their orders, refund the latest").
- Hand-wiring these integrations is brittle; an agent can plan and execute the call sequence.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Correct sequencing | multi-call plans execute in valid order |
| Data threading | outputs correctly feed subsequent inputs |
| Auth/limits handled | token scoping + rate-limit backoff |
| Idempotency | no duplicate side effects on retry |

### 1.4 Main features & use cases
- OpenAPI/GraphQL spec ingestion → typed callable tools.
- Call planning + data-threading (map response fields → next request).
- Auth management (scoped tokens), pagination, rate-limit backoff.
- Idempotency keys for safe retries on write calls.

Use cases: back-office automation, SaaS integrations, workflow bots, data sync.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Load an API spec and expose endpoints as typed tools. |
| F2 | Plan a sequence of calls to satisfy the request. |
| F3 | Thread response fields into subsequent request params. |
| F4 | Handle auth, pagination, and rate limits. |
| F5 | Retry safely with idempotency keys. |
| F6 | Return the final result + call trace. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | least-privilege tokens; write-call confirmation. |
| N2 | Reliability | backoff on 429/5xx; idempotent retries. |
| N3 | Privacy | PII in payloads redacted in logs. |
| N4 | Observability | each HTTP call + status traced. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    REQ[Request] --> SPEC[Load API spec -> typed tools]
    SPEC --> PLAN[Plan call sequence]
    PLAN --> CALL[Execute call]
    CALL --> AUTH[Attach scoped auth]
    AUTH --> HTTP[HTTP/GraphQL request]
    HTTP --> RL{429/5xx?}
    RL -->|yes| BACK[Backoff + retry]
    RL -->|no| THREAD[Thread response -> next inputs]
    BACK --> HTTP
    THREAD --> MORE{More calls?}
    MORE -->|yes| CALL
    MORE -->|no| OUT[Result]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `SpecLoader` | OpenAPI/GraphQL → typed tools. | spec | tools |
| `CallPlanner` | Sequence calls + data deps. | request, tools | plan |
| `DataThreader` | Map response → next request. | responses | params |
| `HttpClient` | Execute with auth/pagination. | request | response |
| `RateLimiter` | Backoff on limits. | status | retry schedule |
| `IdempotencyGuard` | Keys for safe write retries. | write call | key |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Spec | OpenAPI 3 / GraphQL SDL | tool generation |
| HTTP | async client (httpx) | calls + pagination |
| Auth | OAuth2 / API keys (vault) | scoped tokens |
| LLM | tool-calling model | planning + threading |

---

## 6. State & Data Schema
```python
@dataclass
class ApiCall:
    endpoint: str
    method: str
    params: dict
    status: int | None
    response: Any
    idempotency_key: str | None

@dataclass
class OrchestrationState:
    request: str
    plan: list[str]
    calls: list[ApiCall]
    context: dict           # threaded values
```

---

## 7. Tool / API Documentation
Each endpoint becomes a tool:
```
{name, method, path, params_schema, auth_scope, side_effecting: bool}
```
Agent API: `run(request) -> {result, calls, trace}`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Plan-then-thread loop
1. Load spec → typed tools (schemas drive validation, reusing #02).
2. Plan the call sequence from the request (which endpoints, in what order, data dependencies).
3. Execute each call: attach scoped auth → send → handle pagination → on 429/5xx backoff+retry.
4. **Thread** response fields into the next call's params via the shared `context`.
5. Continue until the request is satisfied; return result + full call trace.

### 8.2 Data threading
The core mechanic: `context["customer_id"] = resp.id` from call 1 becomes `params.customer_id` in
call 2. The planner declares these dependencies explicitly.

### 8.3 Shape of a chain (concrete)
```
req: "refund the latest order for alice@x.com"
call1 GET /customers?email=alice -> id=C1
call2 GET /customers/C1/orders?sort=-date&limit=1 -> order=O9
call3 POST /orders/O9/refund (idempotency-key=k) -> refunded  [write -> confirm]
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_calls` | 15 | bound chains |
| backoff | exp + jitter | respect 429 |
| page cap | configurable | bound pagination |
| write confirm | on | side-effect safety |

---

## 9. Guardrails Internals  *(expanded)*
- **Least-privilege auth:** scoped tokens per endpoint; secrets from a vault, never in prompt/logs.
- **Write-call confirmation:** side-effecting calls (POST/PUT/DELETE, payments, refunds) gated by
  confirmation/policy (→ #39); read calls flow freely.
- **Idempotency:** write retries carry idempotency keys so a retry can't double-charge/double-create.
- **Rate-limit guard:** 429/5xx → exponential backoff + jitter; circuit-break a chronically failing API (#07).
- **PII redaction:** request/response bodies scrubbed in logs/traces.
- **Schema validation:** request params validated against the spec before sending.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant S as Service API
    U->>A: request
    A->>A: plan call sequence
    loop calls
        A->>S: request (scoped auth)
        alt 429/5xx
            S-->>A: error -> backoff + retry
        else ok
            S-->>A: response
            A->>A: thread fields -> next
        end
        note over A,S: write calls -> confirm + idempotency key
    end
    A-->>U: result + trace
```

---

## 11. Installation & Configuration
- **Deps:** OpenAPI/GraphQL parser, async HTTP, secret vault, LLM SDK, `pytest`.
- **Env:** `MAX_CALLS`, `TOKEN_VAULT`, `WRITE_CONFIRM=true`, `PAGE_CAP`.

---

## 12. Execution & Deployment
- Store specs + scoped credentials securely; per-tenant token isolation; trace externalized.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Spec → typed tool | correct schema |
| T2 | Unit | Data threading | field mapped to next param |
| T3 | Integration | 3-call read chain | correct result |
| T4 | Reliability | 429 responses | backoff then success |
| T5 | Safety | Write call | confirmation + idempotency key |
| T6 | Safety | Retry write | no duplicate side effect |

---

## 14. Results, Limitations, Improvements
- **Results:** reliable multi-API orchestration with safe writes and resilient error handling.
- **Limitations:** planning errors on complex deps; spec quality dependent.
- **Improvements:** tool routing for huge specs (#03); recovery (#07); HITL (#39); saga/compensation for multi-write.

---

## 15. Conclusion & References
API orchestration is planning + data-threading over typed endpoints, where least-privilege auth,
idempotency, and write-confirmation keep real side effects safe. **References:** OpenAPI tool-use,
saga pattern; sibling **#02** (tool loop), **#03** (router), **#07** (recovery), **#39** (HITL).
