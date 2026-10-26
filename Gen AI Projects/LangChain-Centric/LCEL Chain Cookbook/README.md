# LCEL Chain Cookbook

> **Category:** LangChain-Centric · **Project #11** · slug `lcel-cookbook`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A reference/cookbook project demonstrating **LangChain Expression Language (LCEL)** — composing `prompt → model → output parser` as `Runnable` pipelines, with branching, fallbacks, retries, parallelism, and streaming.
**Problem:** teams write ad-hoc glue code around LLM calls; LCEL gives a composable, streamable, observable standard. **Objectives:** demonstrate every core LCEL pattern as runnable, tested recipes.
**Use cases:** foundation layer every other LangChain project builds on; onboarding reference.

## 2. Requirements
**Functional:** chains for (a) simple prompt→model→parse, (b) branching/routing, (c) fallbacks, (d) parallel map, (e) retriever-in-chain, (f) streaming. **Non-functional:** composable, streamable, traceable, each recipe tested.

## 3. Architecture
```mermaid
flowchart LR
    IN[Input dict] --> P[Prompt Runnable]
    P --> M[Model Runnable]
    M --> O[Output parser Runnable]
    O --> OUT[Typed output]
    M -. fallback .-> M2[Backup model]
    IN -. parallel .-> R[Retriever Runnable]
    R --> P
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Prompt runnable | template + variable injection |
| Model runnable | LLM invocation (sync/stream/batch) |
| Output parser | str/JSON/Pydantic parsing |
| Router runnable | branch by condition |
| Fallback wrapper | try primary → backup on error |
| Parallel runnable | fan-out/fan-in |
| Retriever runnable | optional RAG node |

## 5. Tech Stack
LangChain (LCEL `Runnable`, `RunnableParallel`, `RunnableBranch`, `.with_fallbacks`, `.with_retry`) · an LLM · output parsers.

## 6. Data & Schema
Mostly stateless; optional run log:
```mermaid
erDiagram
    RUN { uuid id PK; string recipe; jsonb input; jsonb output; int tokens; int latency_ms; bool error }
```

## 7. API
`POST /run {recipe, input}` → `{output, trace}`. Recipes: `simple|route|fallback|parallel|rag|stream`.

## 8. Retrieval Internals  ⭐
### 8.1 Role of retrieval here
Retrieval is **one optional Runnable node** in a chain (`RunnableParallel({"context": retriever, "question": passthrough}) | prompt | model`). This project shows *how retrieval composes into LCEL*, not a novel retrieval method.
### 8.2 Technique
| Technique | Role |
|-----------|------|
| Retriever-as-Runnable | pipe retrieved context into the prompt |
| RunnableParallel | fetch context + pass question simultaneously |
### 8.3 Shape
```jsonc
{ "question":"...", "context":[{"chunk_id":"c1","content":"...","score":0.8}] }
```
### 8.4 Ablation
with/without retrieval node; parallel vs sequential context assembly latency.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    IN[Input] --> G1[Input schema validation]
    G1 --> CHAIN[LCEL chain]
    CHAIN --> G2[Output parser validation]
    G2 --> G3[Retry/fallback on parse or model error]
    G3 --> OUT[Output]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Output-parse validation | parser enforces type/schema; failure triggers repair |
| Retry | `.with_retry` on transient errors |
| Fallback | `.with_fallbacks` to backup model/prompt |
| Input validation | validate input dict before the chain |

**Failure handling:** parse failure → auto-fixing parser or fallback; model error → retry then backup.

## 10. Workflow
```mermaid
sequenceDiagram
    participant C as Caller
    participant Chain
    participant M as Model
    C->>Chain: invoke(input)
    Chain->>M: formatted prompt
    alt success
      M-->>Chain: completion
      Chain->>Chain: parse/validate
      Chain-->>C: typed output
    else error
      Chain->>M: fallback/retry
    end
```

## 10b. Backend Design
Thin FastAPI exposing recipes; each recipe is a composed Runnable; streaming via SSE; tracing (LangSmith/OTel) on every run.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Recipe picker | choose chain pattern |
| Input form | provide input dict |
| Streaming output | token stream |
| Trace viewer | see each Runnable step's I/O, tokens, latency |

State: Idle→Streaming→Done/Error.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `BACKUP_MODEL`, `TRACING`. Stateless service; horizontal scale.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | simple recipe | parsed typed output |
| T2 | model raises error | fallback used |
| T3 | malformed model output | auto-fix parser repairs |
| T4 | parallel recipe | context + question assembled concurrently |
| T5 | stream recipe | tokens stream incrementally |
| T6 | rag recipe | retrieved context injected |

## 14. Results, Limitations, Improvements
**Results:** reusable, tested LCEL patterns. **Limitations:** LangChain API churn; abstraction overhead. **Improvements:** add agent/tool recipes (#12), structured output (#18), streaming depth (#16).

## 15. Conclusion & References
LCEL composition patterns as a tested foundation. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: used by #12–#18.
