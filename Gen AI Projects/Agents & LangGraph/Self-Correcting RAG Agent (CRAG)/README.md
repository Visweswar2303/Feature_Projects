# Self-Correcting RAG Agent (CRAG)

> **Category:** Agents & LangGraph · **Project #29** · slug `ag-corrective-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A **Corrective RAG (CRAG)** agent that **grades retrieved documents** and, if they're weak/irrelevant, **re-retrieves or falls back to web search** before answering (Yan et al., 2024).
**Problem:** standard RAG answers even when retrieval is poor, causing hallucination. CRAG adds a relevance-grading + corrective-action loop. **Objectives:** robust answers under imperfect retrieval; measured correction.
**Use cases:** production RAG where corpus coverage is uneven; open-domain QA.

## 2. Requirements
**Functional:** retrieve → grade relevance → {use / re-retrieve / web-search} → generate grounded answer. **Non-functional:** bounded correction loops; grading accuracy; source trust on web fallback.

## 3. Architecture (LangGraph)
```mermaid
flowchart TD
    Q[Question] --> RET[Retrieve]
    RET --> GRADE[Grade documents relevance]
    GRADE --> D{Quality}
    D -->|good| GEN[Generate grounded]
    D -->|ambiguous| REFINE[Refine query → re-retrieve]
    D -->|poor| WEB[Web search fallback]
    REFINE --> GRADE
    WEB --> GEN
    GEN --> OG[Guardrails]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Retriever | first-stage hybrid retrieval (#02) |
| Relevance grader | score each doc relevant/ambiguous/irrelevant |
| Query refiner | rewrite query for re-retrieval |
| Web fallback | external search when corpus fails |
| Generator | grounded cited answer |
| Loop governor | bound correction iterations |

## 5. Tech Stack
LangGraph · retriever (#02) · grader (LLM/classifier) · web search · generator.

## 6. Data & Schema
```mermaid
erDiagram
    RUN { uuid id PK; text question; int corrections; string final_source; text answer }
    GRADE { uuid id PK; uuid run_id FK; uuid chunk_id; string verdict; float score }
```

## 7. API
`POST /ask {question}` → `{answer, citations, corrections, used_web}`

## 8. Retrieval Internals  ⭐ (adaptive retrieval is the point)
### 8.1 Role
CRAG makes retrieval **adaptive**: it grades results and *corrects* when they're inadequate — re-query or web fallback — instead of answering on weak context.
| Technique | Role |
|-----------|------|
| Relevance grading | classify retrieved docs (correct/ambiguous/incorrect) |
| Corrective re-retrieval | refine query and retrieve again |
| Web fallback | external retrieval when corpus insufficient |
| Knowledge refinement | decompose/filter retrieved content to keep only relevant strips |
### 8.2 Decision flow
```mermaid
flowchart LR
    R[Retrieved docs] --> G[Grade]
    G -->|all relevant| USE[Use as-is]
    G -->|mixed| STRIP[Keep relevant strips]
    G -->|none relevant| CORR[Re-retrieve / web]
```
### 8.3 Shape
```jsonc
{ "grades":[{"chunk_id":"c1","verdict":"relevant","score":0.9}],
  "action":"use","used_web":false,"corrections":0 }
```
### 8.4 Ablation
CRAG vs plain RAG on faithfulness/accuracy; grading threshold; web-fallback on/off; correction-loop cap.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan]
    I1 --> RET[Retrieve + grade]
    RET --> G1[Relevance-grading guard - don't answer on poor context]
    G1 --> G2[Correction-loop budget]
    G2 --> G3[Web-source trust floor + indirect-injection defense]
    G3 --> GEN[Generate]
    GEN --> G4[Grounding + citation + refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Relevance gate | refuse/correct instead of answering on irrelevant context |
| Correction budget | cap re-retrieval/web loops |
| Web trust + injection | external results vetted; untrusted content scanned (Greshake et al., 2023) |
| Grounding + refusal | final answer must be grounded; else refuse |

**Failure handling:** corrections exhausted with no good evidence → refuse; web injection → neutralize.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant A as CRAG Agent
    participant R as Retriever
    participant W as Web
    U->>A: ask(question)
    A->>R: retrieve
    R-->>A: docs
    A->>A: grade
    alt poor
      A->>W: web fallback
      W-->>A: fresh docs
    end
    A->>A: generate grounded
    A-->>U: answer + corrections + source
```

## 10b. Backend Design
LangGraph nodes: retrieve → grade → (refine/web) → generate. Grader as LLM/classifier node; loop governor; web fallback with trust + injection defense.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Answer pane | grounded answer + citations |
| Correction trace | shows grading verdicts + corrective actions taken |
| Source badge | corpus vs web |
| Confidence/refusal state | when evidence insufficient |

State: Retrieving→Grading→(Correcting)→Answered/Refused.

## 11–12. Install/Deploy
Env: `RETRIEVER_URL`, `GRADER_MODEL`, `WEB_SEARCH=on`, `MAX_CORRECTIONS`, `TRUST_FLOOR`. LangGraph runtime.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | well-covered question | good grades, answer directly |
| T2 | poorly-covered question | re-retrieve/web fallback then answer |
| T3 | out-of-corpus + no web result | refusal |
| T4 | CRAG vs plain RAG | fewer hallucinations |
| T5 | web injection | neutralized |
| T6 | correction loop | respects budget |

## 14. Results, Limitations, Improvements
**Results:** CRAG reduces hallucination under imperfect retrieval vs plain RAG. **Limitations:** grader accuracy; added latency; web reliability. **Improvements:** Self-RAG decide-to-retrieve (#30), fine-tuned grader, better refinement.

## 15. Conclusion & References
Adaptive, self-correcting RAG with relevance-gating and correction-budget guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: retrieval #02; Self-RAG #30; LangGraph #28.
