# Self-RAG Agent

> **Category:** Agents & LangGraph · **Project #30** · slug `ag-self-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A **Self-RAG** agent that decides **when to retrieve**, generates, and **critiques its own output** using reflection signals — retrieving on-demand and self-assessing relevance and support (Asai et al., 2023).
**Problem:** always-on RAG wastes retrieval on questions the model can answer, and never self-checks grounding. Self-RAG adds adaptive retrieval + self-critique. **Objectives:** retrieve only when useful; verify groundedness before answering.
**Use cases:** cost-efficient RAG, high-trust QA, mixed parametric/retrieved knowledge.

## 2. Requirements
**Functional:** retrieve-or-not decision; generate; self-critique (is it relevant? is it supported?); revise/refuse. **Non-functional:** reflection reliability; bounded reflection loops.

## 3. Architecture (LangGraph)
```mermaid
flowchart TD
    Q[Question] --> DEC{Retrieve?}
    DEC -->|no| GENP[Generate from parametric]
    DEC -->|yes| RET[Retrieve]
    RET --> GENR[Generate grounded]
    GENP --> CRIT[Self-critique: supported? relevant?]
    GENR --> CRIT
    CRIT --> V{Pass?}
    V -->|no| REV[Revise / re-retrieve]
    V -->|yes| ANS[Answer]
    REV --> CRIT
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Retrieval decider | predict whether retrieval is needed |
| Generator | parametric or grounded generation |
| Self-critic | reflection on relevance + support (groundedness) |
| Reviser | revise or re-retrieve on failed critique |
| Loop governor | bound reflection iterations |

## 5. Tech Stack
LangGraph · retriever (#02) · reflection prompts / reflection-token approach (Asai et al., 2023).

## 6. Data & Schema
```mermaid
erDiagram
    RUN { uuid id PK; text question; bool retrieved; int reflections; float support_score; text answer }
```

## 7. API
`POST /ask {question}` → `{answer, retrieved, support_score, reflections, refused}`

## 8. Retrieval Internals  ⭐ (on-demand retrieval + self-assessment)
### 8.1 Role
Self-RAG makes retrieval **on-demand** and adds **self-assessment** of whether retrieved passages support the answer — reflection tokens / critiques decide retrieve, keep, and ground.
| Technique | Role |
|-----------|------|
| Retrieve-or-not decision | skip retrieval for parametric-answerable questions |
| On-demand retrieval | retrieve mid-generation when needed |
| Support self-critique | assess if output is grounded in retrieved evidence |
| Relevance self-critique | assess if retrieved passages are relevant |
### 8.2 Shape
```jsonc
{ "retrieve":true, "retrieved":[{"chunk_id":"c1","relevant":true}],
  "support":"fully_supported", "support_score":0.93 }
```
### 8.3 Ablation
Self-RAG vs always-RAG vs no-RAG on accuracy, retrieval-calls, hallucination; reflection on/off.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan]
    I1 --> DEC[Retrieve-or-not]
    DEC --> GEN[Generate]
    GEN --> G1[Self-critique: groundedness gate]
    G1 --> G2[Relevance critique on retrieved]
    G2 --> G3[Reflection-loop budget]
    G3 --> G4[Refusal if unsupported after revision]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Groundedness gate | answer must be judged supported before release |
| Relevance critique | drop irrelevant retrieved passages |
| Reflection budget | cap self-correction loops |
| Refusal | persistent unsupported → refuse |

**Failure handling:** repeated unsupported critique → refuse; over-retrieval → the decider learns/thresholds to retrieve less.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant A as Self-RAG Agent
    participant R as Retriever
    U->>A: ask(question)
    A->>A: decide retrieve?
    opt retrieve
      A->>R: retrieve
      R-->>A: passages
    end
    A->>A: generate + self-critique (support/relevance)
    alt unsupported
      A->>A: revise / re-retrieve
    end
    A-->>U: answer + support_score
```

## 10b. Backend Design
LangGraph nodes: decide → (retrieve) → generate → critique → (revise). Critic as reflection step; loop governor; groundedness gate before release.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Answer pane | answer + support score |
| Reflection trace | retrieve-decision + critiques |
| "Retrieved?" badge | parametric vs retrieved |
| Refusal state | when unsupported |

State: Deciding→(Retrieving)→Generating→Critiquing→Answered/Refused.

## 11–12. Install/Deploy
Env: `RETRIEVER_URL`, `LLM_MODEL`, `MAX_REFLECTIONS`, `SUPPORT_THRESHOLD`. LangGraph runtime.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | parametric-answerable question | no retrieval, correct answer |
| T2 | knowledge-intensive question | retrieves + grounded |
| T3 | unsupported draft | groundedness gate blocks; revise/refuse |
| T4 | Self-RAG vs always-RAG | fewer retrieval calls, similar/better accuracy |
| T5 | irrelevant retrieved passage | relevance critique drops it |
| T6 | reflection loop | respects budget |

## 14. Results, Limitations, Improvements
**Results:** Self-RAG cuts unnecessary retrieval and improves groundedness via self-critique. **Limitations:** reflection reliability; critic cost; threshold tuning. **Improvements:** trained reflection tokens, combine with CRAG (#29), fine-tuned grounding judge.

## 15. Conclusion & References
Adaptive, self-critiquing RAG with groundedness gating. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: CRAG #29; retrieval #02; LangGraph #28; eval #39.
