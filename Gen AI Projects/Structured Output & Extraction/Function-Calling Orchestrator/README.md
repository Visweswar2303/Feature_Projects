# Function-Calling Orchestrator

> **Category:** Structured Output & Extraction · **Project #44** · slug `struct-function-calling`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Route natural-language requests to **typed functions/APIs** via tool calling, selecting the right function and filling typed arguments — scaling to **large API sets** via tool retrieval (Gorilla; Patil et al., 2023).
**Problem:** with many APIs, listing all tools in the prompt is infeasible and selection degrades; retrieval + typed calling fixes it. **Objectives:** accurate function selection + argument filling at scale, safely.
**Use cases:** API orchestration, assistant backends, plugin routing.

## 2. Requirements
**Functional:** register typed function specs; retrieve relevant tools per request; select + fill args; execute; return typed result. **Non-functional:** argument validation, enum enforcement, missing-param handling, large-toolset scaling.

## 3. Architecture
```mermaid
flowchart LR
    Q[NL request] --> IG[Guardrails]
    IG --> TR[Tool retrieval - top-k relevant specs]
    TR --> SEL[LLM selects function + args]
    SEL --> VAL[Argument validation]
    VAL --> EXE[Execute API]
    EXE --> OUT[Typed result]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Tool registry | typed function/API specs (name, args, types, description) |
| Tool retriever | embed + retrieve relevant specs (for large sets) |
| Selector | choose function + fill typed args |
| Validator | types, enums, required/missing params |
| Executor | call the API; capture result/error |

## 5. Tech Stack
Function calling · tool-spec embeddings + retrieval (Gorilla-style; Patil et al., 2023) · Pydantic validation.

## 6. Data & Schema
```mermaid
erDiagram
    TOOL_SPEC { uuid id PK; string name; jsonb args_schema; text description; vector spec_v }
    CALL { uuid id PK; string tool; jsonb args; jsonb result; bool ok }
```

## 7. API
`POST /invoke {request}` → `{tool, args, result, refused}`

## 8. Retrieval Internals  ⭐ (tool retrieval is the scaling trick)
### 8.1 Role
With hundreds/thousands of APIs, you can't fit all specs in the prompt. **Retrieve the top-k relevant tool specs** by embedding the request against spec embeddings, then let the LLM pick among those.
| Technique | Role |
|-----------|------|
| Tool-spec retrieval | shortlist relevant functions (Gorilla; Patil et al., 2023) |
| Hybrid (name + semantic) | match literal API names + intent |
| Re-rank specs | order candidates for selection |
### 8.2 Shape
```jsonc
{ "request":"convert 10 USD to EUR","retrieved_tools":["currency.convert","fx.rate"],
  "selected":"currency.convert","args":{"amount":10,"from":"USD","to":"EUR"} }
```
### 8.3 Ablation
all-tools-in-prompt vs retrieved-tools (accuracy + tokens) as toolset grows; retrieval top-k.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Request] --> I1[Injection scan]
    I1 --> TR[Tool retrieval]
    TR --> SEL[Select + fill args]
    SEL --> G1[Argument type/enum validation]
    G1 --> G2[Missing-param handling - ask, don't guess]
    G2 --> G3[Tool allowlist + dangerous-action gate]
    G3 --> EXE[Execute]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Argument validation | types/enums/ranges enforced before call |
| Missing-param handling | prompt user for required params instead of hallucinating |
| Enum enforcement | arg values restricted to allowed set |
| Allowlist + dangerous gate | only registered tools; risky ones confirmed |

**Failure handling:** wrong/missing args → re-ask once; no suitable tool → refuse; execution error → report + adapt.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant O as Orchestrator
    participant API
    U->>O: NL request
    O->>O: retrieve relevant tool specs
    O->>O: select function + fill args
    O->>O: validate args
    O->>API: execute
    API-->>O: result
    O-->>U: typed result
```

## 10b. Backend Design
Tool registry + spec embeddings; retriever shortlists specs; selector + validator; executor with allowlist + dangerous-action gating; traces.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Request box | NL request |
| Tool-call view | selected function + args + result |
| Missing-param prompt | ask for required fields |
| Tool catalog | browse available functions |

State: Idle→Retrieving-tools→Selecting→Executing→Done/Refused.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `TOOL_RETRIEVER`, `TOP_K_TOOLS`, `DANGEROUS_TOOLS`. Registry + spec index.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | request matching one API | correct function + args |
| T2 | large toolset | retrieval shortlists; selection stays accurate |
| T3 | invalid enum value | validation rejects |
| T4 | missing required param | asks user |
| T5 | dangerous API | confirmation required |
| T6 | all-tools vs retrieved | retrieved scales better |

## 14. Results, Limitations, Improvements
**Results:** tool retrieval keeps selection accurate + prompts small at scale. **Limitations:** spec quality; ambiguous requests; retrieval misses. **Improvements:** fine-tuned tool-selection model (Gorilla), better spec embeddings, multi-tool chaining (#34).

## 15. Conclusion & References
Scalable function-calling via tool retrieval with argument-validation guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: tool assistant #12; workflow #34; structured output #18.
