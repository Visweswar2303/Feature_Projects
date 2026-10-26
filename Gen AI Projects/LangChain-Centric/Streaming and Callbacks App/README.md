# Streaming and Callbacks App

> **Category:** LangChain-Centric · **Project #16** · slug `lc-streaming`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Demonstrate **token streaming, callback handlers, tracing, and token/cost accounting** in LangChain — the observability + UX layer for any LLM app.
**Problem:** non-streaming apps feel slow; untraced apps are unobservable and costs run away. **Objectives:** low perceived latency, full tracing, enforced cost caps.
**Use cases:** production chat UX, cost governance, debugging.

## 2. Requirements
**Functional:** stream tokens to client (SSE/WebSocket); callback hooks on start/token/end/error; per-request token + cost accounting; tracing export. **Non-functional:** backpressure handling; rate limit; max-token caps.

## 3. Architecture
```mermaid
flowchart LR
    Q[Request] --> IG[Guardrails: rate limit, token cap]
    IG --> LLM[LLM streaming]
    LLM --> CB[Callback handlers]
    CB --> STR[Stream to client SSE]
    CB --> TR[Tracer export]
    CB --> ACC[Token/cost accounting]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Streaming runner | invoke LLM in streaming mode |
| Callback manager | on_llm_start/new_token/end/error hooks |
| SSE/WebSocket layer | push tokens to frontend |
| Tracer | export spans (LangSmith/OTel) |
| Accountant | count tokens, compute cost, enforce cap |
| Guardrails | rate limit, cap, truncation |

## 5. Tech Stack
LangChain callbacks + streaming · FastAPI SSE/WebSocket · tracing backend · pricing table for cost.

## 6. Data & Schema
```mermaid
erDiagram
    REQUEST { uuid id PK; string user_id; int prompt_tokens; int completion_tokens; float cost; int latency_ms; bool capped }
    TRACE_SPAN { uuid id PK; uuid request_id FK; string name; int start_ms; int end_ms; jsonb meta }
    REQUEST ||--o{ TRACE_SPAN : has
```

## 7. API
`GET /stream?message=...` (SSE) → token events then `done`.
`GET /usage?user_id=...` → token/cost summary.

## 8. Retrieval Internals  ⭐
### 8.1 Role
When combined with RAG, **retrieval runs first (non-streamed), then the answer streams**; citations resolve at stream end. This project shows how to interleave retrieval with a streaming response.
| Technique | Role |
|-----------|------|
| Retrieve-then-stream | fetch context, stream generation |
| Streamed-citation resolution | emit citations after token stream completes |
### 8.2 Shape (SSE events)
```
event: token  data: "The"
event: token  data: " refund"
event: citations data: [{"chunk_id":"c1","page":4}]
event: done   data: {"tokens":42,"cost":0.0012}
```
### 8.3 Ablation
streaming vs non-streaming perceived latency; retrieval-before-stream latency.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Request] --> G1[Rate limit per user]
    G1 --> G2[Max-token cap]
    G2 --> STREAM[Stream]
    STREAM --> G3[Cost cap - abort if exceeded mid-stream]
    G3 --> G4[Content safety on streamed output]
    G4 --> OUT[Client]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Rate limiting | per-user QPS/token budgets |
| Max-token cap | hard stop generation length |
| Cost cap | track cost mid-stream; abort if over budget |
| Streaming safety | run safety checks on emerging output; cut stream on violation |

**Failure handling:** cap/safety breach → terminate stream gracefully with a reason event.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant LLM
    U->>API: GET /stream
    API->>LLM: stream invoke
    loop tokens
      LLM-->>API: token (callback)
      API-->>U: SSE token
    end
    API-->>U: SSE done (tokens, cost)
```

## 10b. Backend Design
SSE/WebSocket endpoints; callback manager wiring streaming + tracing + accounting; mid-stream cost/safety abort; pricing table.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Streaming chat | token-by-token render |
| Usage meter | live token/cost display |
| Stop button | cancel stream (abort) |
| Trace link | open span view |

State: Idle→Streaming→Done/Aborted/Error.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `MAX_TOKENS`, `COST_CAP`, `RATE_LIMIT`, `TRACING`. SSE-friendly gateway (no buffering).

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | normal request | tokens stream, done event with stats |
| T2 | exceeds token cap | generation stops at cap |
| T3 | exceeds cost cap mid-stream | stream aborts with reason |
| T4 | unsafe content mid-stream | stream cut |
| T5 | RAG + stream | retrieval first, then stream, citations at end |
| T6 | rate-limit breach | 429 |

## 14. Results, Limitations, Improvements
**Results:** streaming cuts perceived latency; tracing/accounting give observability + cost control. **Limitations:** SSE infra quirks; mid-stream safety latency. **Improvements:** semantic cache (#47) for cost, token-level safety models, structured streaming of tool calls.

## 15. Conclusion & References
Streaming + observability + cost-guardrail layer. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: used by chat projects; cache #47.
