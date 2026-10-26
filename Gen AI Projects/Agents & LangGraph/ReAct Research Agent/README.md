# ReAct Research Agent

> **Category:** Agents & LangGraph · **Project #27** · slug `ag-react-research`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** An agent using the **ReAct** loop (interleaved Reasoning + Acting; Yao et al., 2022) to research a question — search, read, synthesize — producing a cited report.
**Problem:** single-shot LLM answers can't gather/verify multi-source evidence. ReAct lets the model think, call tools, observe, and iterate. **Objectives:** accurate multi-source answers with citations, bounded loops, verified sources.
**Use cases:** research assistant, competitive analysis, literature triage.

## 2. Requirements
**Functional:** ReAct loop (thought→action→observation); tools: web search, vector retrieval, read-page; synthesize cited report. **Non-functional:** step/loop limits, tool-output validation, source trust.

## 3. Architecture
```mermaid
flowchart LR
    Q[Question] --> IG[Guardrails]
    IG --> LOOP[ReAct loop]
    LOOP --> TH[Thought]
    TH --> AC[Action: tool call]
    AC --> TOOLS[Search / Retrieve / Read]
    TOOLS --> OB[Observation]
    OB --> LOOP
    LOOP --> STOP{Enough evidence?}
    STOP -->|yes| SYN[Synthesize cited report]
    STOP -->|no / budget| SYN
    SYN --> OG[Guardrails]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| ReAct controller | drive thought→action→observation loop |
| Tool suite | web search, vector retrieve, page reader |
| Observation parser | structure tool outputs |
| Loop governor | enforce step budget, stop criteria |
| Synthesizer | compose cited report |
| Guardrails | source trust, tool validation, injection |

## 5. Tech Stack
LangChain/LangGraph ReAct agent · search + retriever + reader tools · tracing.

## 6. Data & Schema
```mermaid
erDiagram
    TASK ||--o{ STEP : has
    STEP { uuid id PK; uuid task_id FK; int n; text thought; string action; jsonb observation }
    TASK { uuid id PK; text question; text report; jsonb citations; bool stopped_on_budget }
```

## 7. API
`POST /research {question, max_steps}` → `{report, citations[], steps[], stopped_on_budget}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval is a **tool the agent calls iteratively**, refining queries based on observations. Web search + vector retrieval combined; the agent decides when to retrieve again.
| Technique | Role |
|-----------|------|
| Iterative retrieval | re-query based on what was learned |
| Web + vector hybrid tools | breadth (web) + private corpus (vector) |
| Evidence accumulation | collect + dedup sources across steps |
### 8.2 Shape (a step)
```jsonc
{ "n":2,"thought":"need recent figures","action":"web_search('2026 revenue X')",
  "observation":[{"url":"...","snippet":"...","trust":0.8}] }
```
### 8.3 Ablation
single-shot vs ReAct; step budget; tool mix (web only vs +vector); query-refinement effect.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Question] --> I1[Injection scan]
    I1 --> LOOP[ReAct steps]
    LOOP --> G1[Tool-output validation + source trust]
    G1 --> G2[Loop/step budget - prevent runaway]
    G2 --> SYN[Synthesize]
    SYN --> G3[Citation validation - claims map to sources]
    G3 --> G4[Indirect-injection defense on fetched pages]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Step/loop budget | hard cap on iterations + tool calls |
| Tool-output validation | sanitize/structure observations; reject malformed |
| Source trust | weight/drop low-trust sources |
| Indirect injection | fetched pages are untrusted (Greshake et al., 2023); scan + wrap |
| Citation validation | report claims trace to gathered sources |

**Failure handling:** budget hit → synthesize from gathered evidence + flag incompleteness; no trustworthy sources → refuse.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant A as ReAct Agent
    participant T as Tools
    U->>A: research(question)
    loop until enough / budget
      A->>A: thought
      A->>T: action (search/retrieve/read)
      T-->>A: observation
    end
    A->>A: synthesize cited report
    A-->>U: report + citations + steps
```

## 10b. Backend Design
Agent service running the ReAct loop with a tool registry; each step traced; loop governor enforces budgets; fetched content sandboxed/untrusted.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Research view | question + final cited report |
| Reasoning trace | expandable thought→action→observation steps |
| Source list | gathered sources with trust + links |
| Budget indicator | steps used / limit |

State: Idle→Researching(steps streaming)→Report.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `MAX_STEPS`, `SEARCH_API_KEY`, `VECTOR_DB_URL`, `TRUST_FLOOR`. Agent service + tool backends.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | multi-source question | iterative retrieval + cited report |
| T2 | single-shot vs ReAct | ReAct more accurate/complete |
| T3 | malicious fetched page | indirect injection neutralized |
| T4 | unbounded reasoning | budget stops it |
| T5 | low-trust-only sources | refusal/flag |
| T6 | citation check | claims map to sources |

## 14. Results, Limitations, Improvements
**Results:** ReAct + tools outperforms single-shot on research tasks. **Limitations:** latency/cost of loops; error compounding; source reliability. **Improvements:** reflection (Reflexion #30-adjacent), planning (#31), corrective retrieval (#29), multi-agent (#35–38).

## 15. Conclusion & References
A ReAct research agent with loop budgets, source-trust, and citation guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: LangGraph #28; CRAG #29; planning #31.
