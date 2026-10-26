# Document Chains Comparison

> **Category:** LangChain-Centric · **Project #15** · slug `lc-doc-chains`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Compare LangChain's document-combination strategies — **stuff, map-reduce, refine, map-rerank** — for summarization/QA over multi-document inputs.
**Problem:** choosing the wrong combine strategy wastes tokens or loses information. **Objectives:** quantify quality/cost/latency per strategy.
**Use cases:** summarization pipelines, multi-doc QA, deciding a combine strategy.

## 2. Requirements
**Functional:** run all four chains on the same inputs; return summary/answer + stats. **Non-functional:** token/latency accounting; context-overflow handling.

## 3. Architecture
```mermaid
flowchart LR
    D[Docs] --> C{Chain type}
    C --> ST[Stuff: all in one prompt]
    C --> MR[Map-Reduce: summarize each → combine]
    C --> RF[Refine: iterative update]
    C --> MRk[Map-Rerank: score + pick best]
    ST --> O[Output + stats]
    MR --> O
    RF --> O
    MRk --> O
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Stuff chain | concatenate docs into one prompt |
| Map-reduce chain | per-doc map → reduce combine |
| Refine chain | sequentially refine answer doc-by-doc |
| Map-rerank chain | answer per doc + confidence; pick best |
| Stats collector | tokens, latency, calls |

## 5. Tech Stack
LangChain combine-documents chains · an LLM · retriever (optional) to feed docs.

## 6. Data & Schema
```mermaid
erDiagram
    RUN { uuid id PK; string chain; int n_docs; int tokens; int latency_ms; int llm_calls; float quality }
```

## 7. API
`POST /combine {chain, docs|query, mode:"summary"|"qa"}` → `{output, stats}`
`POST /compare {docs|query}` → per-chain outputs + stats.

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval supplies the document set fed to each chain (reuse #02). The project isolates the **combine** step, holding retrieval constant.
| Technique | Role |
|-----------|------|
| Retrieve-then-combine | fetch docs, then compare combine strategies |
| Context-overflow routing | if docs exceed window, stuff is infeasible → map-reduce/refine |
### 8.2 Shape
```jsonc
{ "docs":[{"id":"d1","content":"..."}], "chain":"map_reduce" }
```
### 8.3 Ablation
stuff vs map-reduce vs refine vs map-rerank on quality/tokens/latency as n_docs grows.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    D[Docs] --> G1[Context-window guard - choose feasible chain]
    G1 --> CHAIN[Combine]
    CHAIN --> G2[Faithfulness vs source]
    G2 --> G3[Truncation policy for overflow]
    G3 --> OUT[Output]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Context-overflow guard | pick/route to a chain that fits the token budget |
| Faithfulness | output claims trace to source docs |
| Truncation policy | deterministic truncation + flag when forced |
| Injection | scan document content (indirect injection) |

**Failure handling:** overflow in stuff → auto-switch to map-reduce (flagged).

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant LLM
    U->>API: /compare(docs)
    loop each chain
      API->>LLM: run chain
      LLM-->>API: output + token/latency
    end
    API-->>U: side-by-side outputs + stats
```

## 10b. Backend Design
Stateless combine service; each chain a module; stats middleware records tokens/latency/calls; overflow router.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Doc input / query | provide inputs |
| Chain picker / compare | run one or all |
| Side-by-side outputs | with token/latency/quality stats |

State: Idle→Running→Results.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `MAX_CONTEXT_TOKENS`. Stateless service.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | few small docs | stuff cheapest, high quality |
| T2 | many docs exceeding window | stuff infeasible → map-reduce |
| T3 | refine vs map-reduce | quality/latency trade-off |
| T4 | map-rerank for extractive QA | picks best-supported answer |
| T5 | unfaithful combine output | faithfulness guard flags |
| T6 | compare mode | full stats table |

## 14. Results, Limitations, Improvements
**Results:** stuff best when it fits; map-reduce scales; refine high-quality but slow; map-rerank good for extractive QA. **Limitations:** quality metric subjectivity; refine latency. **Improvements:** retrieval-aware combine, long-context models, hierarchical summarization (#03).

## 15. Conclusion & References
A document-combine strategy bench with overflow + faithfulness guards. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: long-doc #03; retrieval #02.
