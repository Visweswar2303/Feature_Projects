# Output-Parser and Structured Chain

> **Category:** LangChain-Centric · **Project #18** · slug `lc-structured-output`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Produce **reliable structured output** (JSON/Pydantic) from LLMs using output parsers, auto-fixing parsers, and function/tool-calling structured output — with schema validation and repair.
**Problem:** free-text LLM output is unparseable and unsafe to consume programmatically; models emit malformed JSON. **Objectives:** schema-valid output every time, graceful repair, typed guarantees.
**Use cases:** extraction, API responses, agent arguments, downstream automation.

## 2. Requirements
**Functional:** define Pydantic schema; parse model output to it; auto-fix malformed output; use native function-calling structured output; validate. **Non-functional:** high valid-output rate; bounded repair loops; type safety.

## 3. Architecture
```mermaid
flowchart LR
    IN[Input] --> P[Prompt w/ schema instructions]
    P --> LLM[Model - function calling or text]
    LLM --> PAR[Output parser]
    PAR --> VAL{Schema valid?}
    VAL -->|no| FIX[Auto-fix parser / repair call]
    FIX --> VAL
    VAL -->|yes| OUT[Typed object]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Schema definition | Pydantic model = contract |
| Prompt builder | inject format instructions |
| Parser | parse text → object; or use native structured output |
| Auto-fixer | repair malformed output via a fix LLM call |
| Validator | enforce types/enums/ranges; coerce |
| Repair controller | bound repair attempts |

## 5. Tech Stack
LangChain output parsers (Pydantic/structured/auto-fixing) · function/tool calling for structured output · Pydantic validation.

## 6. Data & Schema
```mermaid
erDiagram
    EXTRACTION { uuid id PK; text input; jsonb output; bool valid; int repairs; int tokens }
```

## 7. API
`POST /extract {input, schema_name}` → `{output, valid, repairs}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval is optional here: **retrieve few-shot examples** matching the schema/domain to improve structured-output accuracy (grounded extraction).
| Technique | Role |
|-----------|------|
| Few-shot example retrieval | provide schema-conformant exemplars |
| Grounded extraction | retrieve source context when extracting facts |
### 8.2 Shape
```jsonc
{ "schema":"Invoice","few_shot":[{"input":"...","output":{"total":120.0}}] }
```
### 8.3 Ablation
native function-calling vs text+parser; few-shot on/off; auto-fix on/off (valid-rate + tokens).

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    LLM[Model output] --> G1[Schema validation - types/enums/required]
    G1 --> G2{Valid?}
    G2 -->|no| G3[Repair loop - bounded]
    G3 --> G1
    G2 -->|yes| G4[Type coercion + range checks]
    G4 --> OUT[Typed object]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Schema validation** | Pydantic enforces structure/types/required fields |
| Constrained decoding / function calling | native structured output reduces malformed cases |
| Repair loop | bounded auto-fix; never infinite |
| Type coercion + ranges | coerce safe types; reject out-of-range |
| Hallucination guard (grounded mode) | extracted values must exist in source |

**Failure handling:** repair budget exhausted → return `valid:false` + error, never emit a guessed object.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant LLM
    U->>API: /extract(input, Invoice)
    API->>LLM: prompt w/ schema (function calling)
    LLM-->>API: structured candidate
    API->>API: validate
    alt invalid
      API->>LLM: repair
    end
    API-->>U: typed object + repairs count
```

## 10b. Backend Design
Schema registry (Pydantic models); native structured-output path preferred, text+parser fallback; bounded repair; validation middleware. Grounded mode retrieves source for fact extraction.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Input + schema picker | choose target schema |
| Structured output viewer | rendered typed object + validity badge |
| Repair indicator | how many fixes were needed |
| Schema browser | available schemas |

State: Idle→Extracting→(Repair)→Valid/Invalid.

## 11–12. Install/Deploy
Env: `LLM_MODEL`, `MAX_REPAIRS`, `STRUCTURED_MODE` (function|parser). Schema registry.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | clean input | valid typed object, 0 repairs |
| T2 | model emits malformed JSON | auto-fix repairs within budget |
| T3 | missing required field | validation fails; repair or invalid |
| T4 | out-of-range value | rejected |
| T5 | function-calling vs parser | function-calling higher valid-rate |
| T6 | grounded extraction with wrong value | hallucination guard flags |

## 14. Results, Limitations, Improvements
**Results:** function-calling + validation yields near-100% valid output; auto-fix recovers the rest. **Limitations:** complex nested schemas; repair cost. **Improvements:** constrained decoding/grammars, extraction project (#43), function-calling orchestrator (#44).

## 15. Conclusion & References
Reliable structured output with schema validation and bounded repair. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: extraction #43; function calling #44.
