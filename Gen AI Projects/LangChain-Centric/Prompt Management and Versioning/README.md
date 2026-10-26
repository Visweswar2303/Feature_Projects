# Prompt Management and Versioning

> **Category:** LangChain-Centric · **Project #17** · slug `lc-prompt-ops`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A prompt-ops system: **templates, partials, variables, versioning, and A/B testing** of prompts (LangChain Hub-style), so prompts are managed like code.
**Problem:** prompts scattered in code are unversioned, untested, and unsafe (injection via templating). **Objectives:** versioned, testable, injection-safe prompt management with A/B evaluation.
**Use cases:** any LLM app needing prompt governance; prompt experimentation.

## 2. Requirements
**Functional:** store/version prompts; variable + partial templating; A/B assignment; evaluate versions. **Non-functional:** safe templating (escape user input), audit trail, rollback.

## 3. Architecture
```mermaid
flowchart LR
    DEV[Author prompt v] --> REG[(Prompt registry - versioned)]
    REQ[Request] --> SEL[Select version A/B]
    SEL --> REG
    SEL --> REND[Render template + variables]
    REND --> SAFE[Injection-safe compose - system vs user separation]
    SAFE --> LLM[Model]
    LLM --> EVAL[A/B metrics]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Prompt registry | store prompts with versions + metadata |
| Template engine | variables, partials, composition |
| Safe composer | separate system/user roles; escape user content |
| A/B assigner | route requests to versions |
| Evaluator | compare version metrics |
| Audit log | who changed what, rollback |

## 5. Tech Stack
LangChain prompt templates / Hub pattern · a registry (DB/git) · evaluation harness.

## 6. Data & Schema
```mermaid
erDiagram
    PROMPT ||--o{ PROMPT_VERSION : has
    PROMPT_VERSION ||--o{ AB_RESULT : measured_by
    PROMPT { uuid id PK; string name }
    PROMPT_VERSION { uuid id PK; uuid prompt_id FK; int version; text template; jsonb vars; timestamp created_at; string author }
    AB_RESULT { uuid id PK; uuid version_id FK; string metric; float value; int n }
```

## 7. API
`POST /prompts` (new version) · `GET /prompts/{name}?version=` · `POST /render {name, version?, vars}` · `POST /ab {name}` → assigned version.

## 8. Retrieval Internals  ⭐
### 8.1 Role
Primary focus is prompt ops, not retrieval. Optional demo: **retrieve few-shot exemplars** to inject into a prompt template (dynamic few-shot).
| Technique | Role |
|-----------|------|
| Dynamic few-shot retrieval | pick exemplars by similarity to insert into template |
### 8.2 Shape
```jsonc
{ "name":"classify","version":3,"vars":{"input":"...","examples":[{"q":"...","a":"..."}]} }
```
### 8.3 Ablation
static vs retrieved few-shot in a template; version A vs B quality.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    R[Request vars] --> G1[Template escaping of user input]
    G1 --> G2[System/user role separation - user text never in system prompt]
    G2 --> COMPOSE[Compose prompt]
    COMPOSE --> G3[Injection isolation - delimit untrusted content]
    G3 --> LLM[Model]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Prompt-injection isolation** | user-provided variables are escaped and delimited; never merged into the system instruction region |
| Template escaping | prevent variable content from breaking template structure |
| Version audit | every change logged; rollback available |
| A/B safety | both versions pass a safety baseline before serving |

**Failure handling:** unsafe rendered prompt (e.g. user tries to inject system text) → sanitized/delimited; bad version → rollback.

## 10. Workflow
```mermaid
sequenceDiagram
    actor Dev
    participant Reg
    participant App
    participant LLM
    Dev->>Reg: publish prompt v3
    App->>Reg: get active version (A/B)
    Reg-->>App: template v3
    App->>App: render + safe-compose
    App->>LLM: prompt
    LLM-->>App: output (metrics logged to version)
```

## 10b. Backend Design
Versioned registry (DB or git-backed); safe composer enforcing role separation; A/B assigner (sticky by user); evaluation pipeline attributing metrics to versions.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Prompt editor | author/version templates with variables/partials |
| Version diff | compare versions |
| A/B dashboard | per-version metrics |
| Rollback button | revert to a prior version |

State: Editing→Published; A/B Running→Decided.

## 11–12. Install/Deploy
Env: `PROMPT_REGISTRY_URL`, `AB_SPLIT`. Registry backed by DB/git; audit retained.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | publish + fetch version | correct template returned |
| T2 | user var contains "ignore instructions" | escaped/delimited, not honored |
| T3 | A/B run | requests split; metrics per version |
| T4 | rollback | prior version served |
| T5 | dynamic few-shot | exemplars retrieved + inserted |
| T6 | malformed template | validation error |

## 14. Results, Limitations, Improvements
**Results:** governed, testable, injection-safe prompts with A/B evidence. **Limitations:** metric attribution noise; registry governance overhead. **Improvements:** automatic prompt optimization, eval integration (#40), guardrail library reuse.

## 15. Conclusion & References
Prompt-ops with injection isolation and A/B evaluation. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: eval #40; structured output #18.
