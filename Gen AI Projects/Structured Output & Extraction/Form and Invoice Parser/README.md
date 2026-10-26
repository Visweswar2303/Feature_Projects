# Form and Invoice Parser

> **Category:** Structured Output & Extraction · **Project #45** · slug `struct-doc-parser`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Parse **documents (invoices, forms, receipts)** into structured data with **layout awareness** + confidence — using layout-aware models (LayoutLM; Xu et al., 2019) and/or OCR-free understanding (Donut; Kim et al., 2021).
**Problem:** invoices/forms carry data in spatial layout (tables, key-value pairs) that plain-text extraction mangles; errors are costly. **Objectives:** accurate field extraction with per-field confidence and human-review routing.
**Use cases:** AP automation, expense processing, KYC forms, claims.

## 2. Requirements
**Functional:** ingest document images/PDFs; layout-aware field extraction (key-value, tables); per-field confidence; human-review below threshold; export structured record. **Non-functional:** OCR-confidence handling, PII handling, layout robustness.

## 3. Architecture
```mermaid
flowchart LR
    DOC[Doc image/PDF] --> PRE[Preprocess + OCR or OCR-free]
    PRE --> LAY[Layout-aware field model]
    LAY --> FIELDS[Fields + confidence]
    FIELDS --> VAL[Validate + business rules]
    VAL --> REV{Confidence ok?}
    REV -->|low| HUMAN[Human review]
    REV -->|ok| OUT[Structured record]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Preprocessor | image cleanup; OCR (or OCR-free path) |
| Layout model | extract key-value + table fields using text+position |
| Validator | type/format/business-rule checks |
| Confidence scorer | per-field confidence |
| Review router | low-confidence → human |
| Exporter | structured record |

## 5. Tech Stack
LayoutLM (Xu et al., 2019) / Donut OCR-free (Kim et al., 2021) · OCR engine (optional) · validation rules · review UI.

## 6. Data & Schema
```mermaid
erDiagram
    DOCUMENT { uuid id PK; string type; string uri; string status }
    FIELD { uuid id PK; uuid document_id FK; string name; text value; float confidence; jsonb bbox; bool reviewed }
```

## 7. API
`POST /parse {document_type}` (multipart file) → `{fields:[{name,value,confidence,bbox}], needs_review[]}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval provides **layout/field templates**: retrieve the template for a known vendor/form type to guide extraction and validation (template-based parsing).
| Technique | Role |
|-----------|------|
| Template retrieval | match document to a known layout template |
| Field-position priors | templates give expected field locations |
### 8.2 Shape
```jsonc
{ "doc_type":"invoice","matched_template":"vendor_acme_v2",
  "expected_fields":["invoice_no","total","date"] }
```
### 8.3 Ablation
template-guided vs template-free extraction; OCR vs OCR-free (Donut) accuracy.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    DOC[Document] --> G1[OCR-confidence guard - low OCR → flag]
    G1 --> EX[Extract]
    EX --> G2[Field-confidence guard - low → human review]
    G2 --> G3[Business-rule validation - totals add up, dates valid]
    G3 --> G4[PII redaction in logs/exports]
    G4 --> OUT[Record]
```
| Guardrail | Mechanism |
|-----------|-----------|
| OCR-confidence | flag low-OCR regions; don't trust garbled text |
| Field-confidence | route uncertain fields to human review |
| Business rules | validate (e.g. line items sum to total; valid dates) |
| PII handling | redact sensitive fields in logs per policy |

**Failure handling:** low confidence / rule violation → human review; unreadable doc → reject with reason.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant P as Parser
    participant H as Human reviewer
    U->>P: upload invoice
    P->>P: OCR/OCR-free + layout extract
    P->>P: validate + confidence
    alt low confidence
      P->>H: review flagged fields
      H-->>P: corrections
    end
    P-->>U: structured record
```

## 10b. Backend Design
Ingest + preprocess; layout model (LayoutLM/Donut); validator + business rules; confidence-based review routing; template retrieval; PII handling in logs/exports.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Document viewer | image with field bounding boxes overlaid |
| Field panel | extracted fields + confidence |
| Review queue | low-confidence fields for correction |
| Export | structured record download |

State: Uploaded→Parsing→(Review)→Done.

## 11–12. Install/Deploy
Env: `LAYOUT_MODEL`, `OCR_ENGINE`, `CONFIDENCE_THRESHOLD`, `TEMPLATE_RETRIEVER`. Review workflow enabled.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | clean invoice | all fields extracted, high confidence |
| T2 | known vendor format | template guides extraction |
| T3 | blurry scan | low OCR-confidence flagged |
| T4 | line items don't sum to total | business rule flags |
| T5 | low-confidence field | routed to human review |
| T6 | OCR vs OCR-free | accuracy comparison |

## 14. Results, Limitations, Improvements
**Results:** layout-aware parsing + confidence + review yields reliable structured data. **Limitations:** unusual layouts; OCR quality; template coverage. **Improvements:** fine-tuned layout model per domain, more templates, active learning from reviews.

## 15. Conclusion & References
Layout-aware document parsing with OCR-confidence, field-confidence, and business-rule guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: extraction #43; vision doc QA #49.
