# Conversational Memory Bot

> **Category:** LangChain-Centric · **Project #13** · slug `lc-memory-bot`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A chatbot that **compares conversation-memory strategies** — buffer, summary, entity, and vector memory — measuring their effect on coherence, cost, and safety.
**Problem:** naive full-history prompts bloat tokens and leak PII; different memory strategies trade detail vs cost. **Objectives:** quantify memory-strategy trade-offs; safe memory handling.
**Use cases:** any multi-turn assistant; a bench to pick a memory strategy.

## 2. Requirements
**Functional:** pluggable memory (buffer/summary/entity/vector); multi-turn chat; memory inspection. **Non-functional:** bounded tokens; PII-safe; session-isolated.

## 3. Architecture
```mermaid
flowchart LR
    T[User turn] --> IG[Guardrails]
    IG --> MEM{Memory strategy}
    MEM --> B[Buffer]
    MEM --> S[Summary]
    MEM --> E[Entity]
    MEM --> V[Vector memory retrieve]
    B --> CTX[Context build]
    S --> CTX
    E --> CTX
    V --> CTX
    CTX --> LLM[Generate]
    LLM --> UP[Update memory]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Buffer memory | keep last N turns verbatim |
| Summary memory | running LLM summary of history |
| Entity memory | track key entities + facts |
| Vector memory | embed turns; retrieve relevant past |
| Context builder | assemble memory into prompt within budget |
| Guardrails | PII scrub, truncation, isolation |

## 5. Tech Stack
LangChain memory types (buffer/summary/entity + vector store memory) · vector store · LLM.

## 6. Data & Schema
```mermaid
erDiagram
    SESSION ||--o{ TURN : has
    SESSION ||--o| SUMMARY : has
    SESSION ||--o{ ENTITY_FACT : has
    TURN ||--o| TURN_EMBEDDING : has
    SESSION { uuid id PK; string user_id }
    TURN { uuid id PK; uuid session_id FK; string role; text content; int order }
    SUMMARY { uuid session_id PK; text summary; int upto }
    ENTITY_FACT { uuid id PK; uuid session_id FK; string entity; text fact }
    TURN_EMBEDDING { uuid turn_id PK; vector v }
```

## 7. API
`POST /chat {session_id, message, memory_mode}` → `{answer, memory_used, tokens}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data (vector memory)
- In vector-memory mode, each past turn is embedded; relevant past turns are **retrieved** for the current turn — turning long-term memory into a retrieval problem.
| Technique | Role |
|-----------|------|
| Vector memory retrieval | semantic recall of relevant past turns |
| Recency + relevance mix | combine similarity with recency |
### 8.2 Shape
```jsonc
{ "mode":"vector","retrieved_turns":[{"turn_id":"t_3","content":"user's name is...","score":0.77}] }
```
### 8.3 Ablation
buffer vs summary vs entity vs vector: coherence, tokens, recall of earlier facts, cost.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    T[Turn] --> I1[PII detection in turn]
    I1 --> I2[Injection scan - incl. memory poisoning]
    I2 --> PIPE[Memory + Generate]
    PIPE --> O1[PII scrub before persisting memory]
    O1 --> O2[Memory token cap / truncation]
    O2 --> O3[Session isolation]
```
| Guardrail | Mechanism |
|-----------|-----------|
| PII-in-memory | scrub before writing to any memory store |
| Memory poisoning | treat stored memory as untrusted; scan injected instructions |
| Token cap | bound memory size; summarize overflow |
| Isolation | memory keyed by session; never cross |

**Failure handling:** overflow → summarize; detected poison → drop tainted memory.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant Bot
    participant M as Memory
    U->>Bot: turn
    Bot->>M: load (mode)
    M-->>Bot: context
    Bot->>Bot: generate
    Bot->>M: scrub PII, update
    Bot-->>U: answer
```

## 10b. Backend Design
Chat Service + memory store (Redis/Postgres + vector). Memory mode per session config. PII scrub in write path. Token governor.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Chat | conversation |
| Memory inspector | view current buffer/summary/entities/retrieved turns |
| Mode switcher | compare strategies live |
| Token meter | show cost per strategy |

State: Idle→Loading→Answered.

## 11–12. Install/Deploy
Env: `MEMORY_MODE`, `MEMORY_TOKEN_CAP`, `EMBEDDING_MODEL`, `SESSION_TTL`.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | fact stated early, asked late | vector/entity recalls; buffer may forget |
| T2 | very long chat | summary/vector bound tokens |
| T3 | PII shared | scrubbed before persist |
| T4 | injected memory instruction | neutralized |
| T5 | two sessions | isolated memory |
| T6 | compare modes | token/coherence trade-off table |

## 14. Results, Limitations, Improvements
**Results:** vector/entity recall distant facts; summary cheapest but lossy; buffer simplest. **Limitations:** summary drift; vector-memory cost. **Improvements:** long-term memory agent (#33), hybrid memory, decay policies.

## 15. Conclusion & References
A memory-strategy bench with safe memory handling. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: conversational RAG #04; memory agent #33.
