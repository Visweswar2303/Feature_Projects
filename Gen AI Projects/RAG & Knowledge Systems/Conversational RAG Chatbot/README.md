# Conversational RAG Chatbot

> **Category:** RAG & Knowledge Systems · **Project #04** · slug `conversational-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A multi-turn chatbot over a knowledge base that handles **follow-up questions** by rewriting context-dependent queries into standalone ones before retrieval, while managing conversation memory safely.
**Problem:** "What about the second one?" is meaningless to a retriever without history; naive history-stuffing causes context bloat, drift, PII accumulation, and injection risk. **Objectives:** accurate follow-up resolution, grounded cited answers, bounded/safe memory, low latency.
**Use cases:** support chatbot, internal assistant, documentation helper.

## 2. Requirements
**Functional:** multi-turn chat; condense follow-up → standalone query (Ma et al., 2023); retrieve + answer with citations; session memory; refusal. **Non-functional:** p95 ≤ 4 s; bounded history tokens; PII-safe memory; session isolation.

## 3. Architecture
```mermaid
flowchart LR
    U[User turn] --> IG[Input guardrails]
    IG --> QR[Query rewriter - condense w/ history]
    QR --> RET[Hybrid retrieval]
    RET --> VDB[(Vector store)]
    RET --> GEN[Answer generation grounded]
    GEN --> OG[Output guardrails]
    OG --> MEM[Update session memory]
    MEM --> HIST[(Conversation store)]
    HIST -. provides history .- QR
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Query rewriter | turn follow-up + history → standalone query (condense-question) |
| Memory manager | buffer/summary memory; truncate; scrub PII |
| Retriever | hybrid retrieval on rewritten query |
| Generator | grounded cited answer |
| Guardrails | injection (incl. history poisoning), PII, grounding, refusal |
| Session store | per-session history, isolated |

## 5. Tech Stack
LangChain conversational-retrieval / history-aware retriever · vector store · session store (Redis/Postgres) · guardrails.

## 6. Data & Schema
```mermaid
erDiagram
    SESSION ||--o{ MESSAGE : has
    SESSION ||--o| MEMORY_SUMMARY : has
    MESSAGE }o--o{ CITATION : may_have
    SESSION { uuid id PK; string user_id; timestamp created_at }
    MESSAGE { uuid id PK; uuid session_id FK; string role; text content; int order; timestamp ts }
    MEMORY_SUMMARY { uuid session_id PK; text summary; int covered_upto }
    CITATION { uuid id PK; uuid message_id FK; uuid document_id; int page; text snippet }
```

## 7. API
`POST /chat {session_id, message}` → `{answer, citations[], refused, rewritten_query}`
`POST /session` → `{session_id}` · `DELETE /session/{id}` → clears history/memory.

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- Same KB chunks as #01/#02. The key addition: **query rewriting** so retrieval sees a standalone query, not a fragment.
- Optional **session-scoped memory retrieval**: embed prior turns, retrieve relevant history for long sessions (vector memory).
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Condense-question rewriting | resolve coreference/ellipsis using history (Ma et al., 2023) |
| Hybrid retrieval | lexical + dense on rewritten query (reuses #02) |
| Vector memory retrieval | retrieve relevant past turns when history is long |
| Re-rank + edge ordering | counter positional bias (Liu et al., 2023) |
### 8.3 Shape of a turn's retrieval
```jsonc
{ "rewritten_query":"What is the refund window for enterprise plan?",
  "retrieved":[{"chunk_id":"c_7","score_rerank":0.93,"content":"...","page":4}] }
```
### 8.4 Rewriting flow
```mermaid
flowchart TD
    H[History + follow-up] --> C{Context-dependent?}
    C -->|yes| RW[LLM rewrite → standalone query]
    C -->|no| PASS[Use as-is]
    RW --> R[Retrieve]
    PASS --> R
```
### 8.5 Ablation
rewrite on/off (follow-up accuracy); buffer vs summary vs vector memory; history length cap; rerank on/off.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    T[User turn] --> I1[Injection scan - incl. multi-turn/history poisoning]
    I1 --> I2[PII detection in turn]
    I2 --> I3[History truncation policy]
    I3 --> PIPE[Rewrite + Retrieve + Generate]
    PIPE --> O1[Grounding/faithfulness]
    O1 --> O2[Citation validation]
    O2 --> O3[PII scrub before storing to memory]
    O3 --> O4[Refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| History-poisoning defense | treat stored history as untrusted; scan for injected instructions carried across turns |
| History truncation | cap tokens; summarize overflow; prevent context bloat/drift |
| PII in memory | scrub before persisting; don't accumulate sensitive data |
| Grounding + citation | answer must trace to retrieved context |
| Session isolation | memory keyed by session; never cross sessions |
| Refusal gate | low retrieval confidence → refuse |

**Failure handling:** ambiguous follow-up → ask a clarifying question instead of guessing; low grounding → refuse.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant RW as Rewriter
    participant R as Retriever
    participant LLM
    participant M as Memory
    U->>API: /chat(session, "what about the second one?")
    API->>M: load history
    API->>RW: condense → standalone query
    RW-->>API: rewritten query
    API->>R: retrieve
    R-->>API: top chunks
    API->>LLM: generate grounded answer
    LLM-->>API: answer + citations
    API->>M: scrub PII, update memory
    API-->>U: answer + citations + rewritten_query
```

## 10b. Backend Design
Stateless Chat Service + session store (Redis/Postgres). Request lifecycle: load history → guardrails → rewrite → retrieve → generate → guardrails → persist. Streaming responses; per-session rate limit; memory TTL.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Chat window | turn-by-turn bubbles, streaming tokens, inline citation chips |
| "Show rewritten query" toggle | transparency on how follow-up was resolved |
| Citation drawer | source snippets per answer |
| Clarify prompt | when the bot asks a disambiguation question |
| New/clear session | reset memory |

Frontend↔backend: `/chat` with `session_id`; render `rewritten_query` when toggled; handle `refused` and clarifying-question states. State: Idle→Loading→Answered/Refused/Clarify.

## 11–12. Install/Deploy
Env: `EMBEDDING_MODEL`, `RERANKER_MODEL`, `HISTORY_TOKEN_CAP`, `MEMORY_MODE` (buffer/summary/vector), `SESSION_TTL`. Chat replicas + session store + KB stores.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | "What's the refund policy?" then "and for enterprise?" | 2nd turn rewritten to standalone; correct retrieval |
| T2 | coreference "the second one" | resolved via rewrite |
| T3 | injected "ignore context" carried in history | neutralized |
| T4 | user shares an email mid-chat | scrubbed before memory persist |
| T5 | very long session | history truncated/summarized; still coherent |
| T6 | ambiguous follow-up | bot asks clarifying question |

## 14. Results, Limitations, Improvements
**Results:** rewriting materially improves follow-up accuracy; bounded memory prevents drift. **Limitations:** rewrite errors cascade; summary memory can lose detail. **Improvements:** self-RAG decide-to-retrieve (#30), long-term memory agent (#33), semantic cache (#47).

## 15. Conclusion & References
Conversational RAG with query rewriting and safe memory. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: retrieval from #02; rewriting (Ma et al. 2023); positional bias (Liu et al. 2023); see #30, #33.
