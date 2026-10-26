# Collaborative Writing Crew

> **Category:** Multi-Agent Systems · **Project #37** · slug `ma-writing-crew`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A pipeline **crew** — researcher → writer → editor → fact-checker — that collaboratively produces a polished, verified document, each agent with a defined role and SOP (MetaGPT-style SOP encoding; Hong et al., 2023).
**Problem:** one agent can't research, draft, edit, and verify equally well; a role pipeline with a fact-check gate yields better, grounded documents. **Objectives:** high-quality verified writing with citations.
**Use cases:** reports, articles, documentation, briefs.

## 2. Requirements
**Functional:** research (retrieve sources); write draft; edit for clarity/style; fact-check claims against sources; finalize. **Non-functional:** fact-check gate, plagiarism/citation check, role SOPs.

## 3. Architecture
```mermaid
flowchart LR
    T[Topic] --> RES[Researcher - retrieve sources]
    RES --> WRI[Writer - draft w/ citations]
    WRI --> EDI[Editor - clarity/style]
    EDI --> FC[Fact-checker - verify claims]
    FC --> G{All claims supported?}
    G -->|no| WRI
    G -->|yes| OUT[Final document]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Researcher | retrieve + organize sources |
| Writer | draft grounded in sources with citations |
| Editor | improve structure/clarity/tone |
| Fact-checker | verify each claim against sources |
| Finalizer | assemble final + bibliography |

## 5. Tech Stack
LangGraph / CrewAI-style roles · retriever for research + verification · LLM per role.

## 6. Data & Schema
```mermaid
erDiagram
    DOC ||--o{ CLAIM : contains
    DOC { uuid id PK; text topic; text content; string status }
    CLAIM { uuid id PK; uuid doc_id FK; text text; jsonb sources; string verdict }
```

## 7. API
`POST /write {topic, length}` → `{document, citations[], unverified_claims[]}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval appears twice: **researcher retrieval** (gather sources) and **fact-checker retrieval** (verify each written claim against sources). Two different retrieval purposes in one pipeline.
| Technique | Role |
|-----------|------|
| Research retrieval | breadth-gathering of sources |
| Verification retrieval | per-claim evidence lookup |
| Citation linking | map claims → sources |
### 8.2 Shape (a claim)
```jsonc
{ "claim":"Revenue grew 12%","sources":[{"chunk_id":"c3","supports":true}],"verdict":"supported" }
```
### 8.3 Ablation
crew vs single-agent writing quality; fact-check gate on/off (hallucination rate).

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    DRAFT[Draft] --> G1[Fact-checker - every claim verified vs sources]
    G1 --> G2[Citation validation - real sources]
    G2 --> G3[Plagiarism / copy check]
    G3 --> G4[Unsupported-claim gate - revise or flag]
    G4 --> OUT[Final]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Fact-check gate | unsupported claims block finalization → revise |
| Citation validation | citations map to real retrieved sources |
| Plagiarism check | detect verbatim copying; enforce paraphrase+cite |
| Injection defense | retrieved sources untrusted; scan |

**Failure handling:** unsupported claims → send back to writer (bounded); persistent → flag as unverified in output.

## 10. Workflow
```mermaid
sequenceDiagram
    participant R as Researcher
    participant W as Writer
    participant E as Editor
    participant F as Fact-checker
    R->>W: sources
    W->>E: draft + citations
    E->>F: edited draft
    F->>F: verify each claim
    alt unsupported
      F->>W: revise
    else all supported
      F-->>R: final document
    end
```

## 10b. Backend Design
Pipeline of role agents (LangGraph); researcher + fact-checker share retriever (different queries); fact-check gate enforced before finalize; citations tracked per claim.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Document view | final doc with inline citations |
| Claim map | each claim → supporting source + verdict |
| Pipeline status | researcher/writer/editor/fact-checker progress |
| Unverified panel | any flagged claims |

State: Researching→Writing→Editing→Fact-checking→Final.

## 11–12. Install/Deploy
Env: role models, `RETRIEVER_URL`, `MAX_REVISIONS`, `PLAGIARISM_CHECK=on`.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | topic with available sources | grounded, cited document |
| T2 | crew vs single-agent | fewer hallucinations, better quality |
| T3 | writer invents a stat | fact-checker catches; revise |
| T4 | copied passage | plagiarism check flags |
| T5 | unverifiable claim | flagged as unverified |
| T6 | citation points to wrong source | validation catches |

## 14. Results, Limitations, Improvements
**Results:** role pipeline + fact-check gate yields higher-quality, better-grounded documents. **Limitations:** cost/latency of multiple agents; fact-checker reliability. **Improvements:** debate-based fact-check (#36), learned editor, human review step (#32).

## 15. Conclusion & References
Collaborative writing crew with a fact-check gate as the central guardrail. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: debate #36; HITL review #32; retrieval #02.
