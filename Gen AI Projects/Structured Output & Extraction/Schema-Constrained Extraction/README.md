# Schema-Constrained Extraction

> **Category:** Structured Output & Extraction · **Project #43** · slug `struct-extraction`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Extract **structured records** from unstructured text into a **strict schema** (entities, fields, relations) with validation and repair — e.g. contracts → {parties, dates, amounts}.
**Problem:** downstream systems need typed data, not prose; naive extraction is malformed or hallucinated. **Objectives:** schema-valid, source-grounded extraction with confidence.
**Use cases:** document processing, data entry automation, knowledge-base population.

## 2. Requirements
**Functional:** define target schema; extract via constrained/function-calling; validate; repair; ground each field to source span. **Non-functional:** high valid-rate, grounding (no invented values), confidence per field.

## 3. Architecture
```mermaid
flowchart LR
    DOC[Text] --> IG[Guardrails]
    IG --> EX[Extract - function calling + few-shot]
    EX --> VAL[Schema validation]
    VAL --> FIX{Valid?}
    FIX -->|no| REPAIR[Repair]
    REPAIR --> VAL
    FIX -->|yes| GND[Ground fields to source spans]
    GND --> OUT[Typed record + confidence]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Schema registry | target record schema (Pydantic) |
| Extractor | function-calling extraction w/ few-shot |
| Validator | types/enums/required/ranges |
| Repair loop | fix malformed output |
| Grounder | map each field to a source span; confidence |

## 5. Tech Stack
Function-calling structured output (reuse #18) · few-shot example retrieval · validation · span grounding.

## 6. Data & Schema
```mermaid
erDiagram
    EXTRACTION { uuid id PK; text source; jsonb record; bool valid; int repairs }
    FIELD_GROUND { uuid id PK; uuid extraction_id FK; string field; text span; float confidence }
```

## 7. API
`POST /extract {text, schema_name}` → `{record, valid, fields:[{name,value,span,confidence}]}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval supplies **few-shot exemplars** (schema-conformant examples similar to the input) and, for long documents, **retrieves the relevant section** to extract from.
| Technique | Role |
|-----------|------|
| Few-shot retrieval | pick similar labeled examples to guide extraction |
| Section retrieval | locate the passage containing the target fields |
### 8.2 Shape
```jsonc
{ "schema":"Contract","few_shot":[{"text":"...","record":{"amount":1000}}],
  "section":"Payment Terms" }
```
### 8.3 Ablation
few-shot on/off; function-calling vs parser; section-retrieval for long docs.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    DOC[Text] --> EX[Extract]
    EX --> G1[JSON-schema validation]
    G1 --> G2[Constrained decoding / function calling]
    G2 --> G3[Grounding: each value must appear in source]
    G3 --> G4[Confidence threshold → human review]
    G4 --> OUT[Record]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Schema validation | types/enums/required enforced |
| Grounding | every extracted value must trace to a source span; invented values rejected |
| Confidence gating | low-confidence fields flagged for human review |
| PII handling | detect/redact per policy |
| Repair loop | bounded auto-fix |

**Failure handling:** ungrounded value → drop/flag; low confidence → route to human; repair budget hit → mark invalid.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant E as Extractor
    U->>E: extract(text, Contract)
    E->>E: function-calling extraction
    E->>E: validate schema
    E->>E: ground each field to span
    E-->>U: typed record + per-field confidence
```

## 10b. Backend Design
Schema registry; function-calling extractor; validator + bounded repair; span grounder; confidence-based human-review routing.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Document + extraction view | source with highlighted field spans |
| Record editor | typed fields, confidence badges |
| Review queue | low-confidence fields for human check |
| Schema picker | choose target schema |

State: Idle→Extracting→(Repair/Review)→Done.

## 11–12. Install/Deploy
Env: `EXTRACTION_LLM`, `MAX_REPAIRS`, `CONFIDENCE_THRESHOLD`, `FEWSHOT_RETRIEVER`. Schema registry.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | clean contract | valid record, grounded fields |
| T2 | invented value by model | grounding guard rejects |
| T3 | malformed output | repaired |
| T4 | ambiguous field | low confidence → review |
| T5 | long document | section retrieval finds fields |
| T6 | PII field | handled per policy |

## 14. Results, Limitations, Improvements
**Results:** schema-valid, grounded extraction with confidence. **Limitations:** complex/nested schemas; ambiguous text; grounding on paraphrased values. **Improvements:** fine-tuned extractor, constrained grammars, doc parser integration (#45).

## 15. Conclusion & References
Grounded schema-constrained extraction with validation + confidence guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: structured output #18; function calling #44; doc parser #45.
