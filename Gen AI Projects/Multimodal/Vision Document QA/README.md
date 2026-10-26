# Vision Document QA

> **Category:** Multimodal · **Project #49** · slug `mm-vision-docqa`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Answer questions over **scanned documents / screenshots** using a vision-language model + layout-aware retrieval — "what's the total on page 3?", "what does this diagram show?" — reading documents visually rather than via error-prone OCR-then-text.
**Problem:** OCR loses layout and introduces errors; text-only QA can't handle visual structure. **Objectives:** accurate visual document QA with page/region grounding and OCR-confidence handling. Uses OCR-free understanding (Donut; Kim et al., 2021) and/or layout models (LayoutLM; Xu et al., 2019).
**Use cases:** contract/report QA over scans, screenshot assistants, archival document search.

## 2. Requirements
**Functional:** ingest document pages/images; layout-aware page/region retrieval; vision-LM answers with region citations. **Non-functional:** OCR-confidence guard, PII redaction in images, region grounding.

## 3. Architecture
```mermaid
flowchart TB
    subgraph Index
        D[Doc pages/images] --> LAY[Layout + region segmentation]
        LAY --> EMB[Page/region embeddings + optional OCR text]
        EMB --> VDB[(Vector store)]
    end
    subgraph Query
        Q[Question] --> IG[Guardrails]
        IG --> RET[Retrieve relevant pages/regions]
        RET --> VDB
        RET --> VLM[Vision-LM answer]
        VLM --> OG[Guardrails: grounding, PII]
    end
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Layout segmenter | detect regions (text blocks, tables, figures) |
| Indexer | embed pages/regions (+ optional OCR text) |
| Retriever | find relevant pages/regions for the question |
| Vision-LM | answer by reading the retrieved image regions |
| Guardrails | OCR-confidence, grounding, PII |

## 5. Tech Stack
Vision-language model · Donut (OCR-free; Kim et al., 2021) / LayoutLM (Xu et al., 2019) · optional OCR · vector store.

## 6. Data & Schema
```mermaid
erDiagram
    DOCUMENT ||--o{ PAGE : has
    PAGE ||--o{ REGION : has
    REGION ||--|| EMBEDDING : has
    DOCUMENT { uuid id PK; string title }
    PAGE { uuid id PK; uuid document_id FK; int number; string image_uri }
    REGION { uuid id PK; uuid page_id FK; string kind; jsonb bbox; text ocr_text; float ocr_conf }
    EMBEDDING { uuid region_id PK; vector v }
```

## 7. API
`POST /ask {document_id, question}` → `{answer, citations:[{page,bbox,snippet}], refused}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- Unit: **page or region** (text block/table/figure) with bbox + optional OCR text + embedding.
- Layout-aware chunking segments pages into meaningful regions, each independently retrievable.
| Technique | Role |
|-----------|------|
| Region/page retrieval | locate where the answer is on which page |
| Layout-aware segmentation | regions respect document structure |
| Hybrid (OCR text + visual) | combine OCR keyword match + visual embedding |
### 8.2 Shape
```jsonc
{ "region_id":"r_12","page":3,"kind":"table","bbox":[x,y,w,h],
  "ocr_text":"Total 1,240","ocr_conf":0.97,"score":0.86 }
```
### 8.3 Ablation
region vs full-page retrieval; OCR-text+visual vs visual-only; layout segmentation effect.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Question] --> I1[Injection scan - incl. text-in-image/OCR]
    I1 --> RET[Retrieve pages/regions]
    RET --> G1[OCR-confidence guard - low → caution/verify]
    G1 --> VLM[Vision-LM answer]
    VLM --> G2[Visual grounding - answer supported by region]
    G2 --> G3[PII redaction in images/citations]
    G3 --> G4[Region citation + refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| OCR-confidence | low-confidence regions flagged; don't assert garbled text |
| Visual grounding | answer must be supported by the cited region (VLM verification) |
| PII redaction | mask sensitive data in images/snippets |
| Injection via image text | OCR'd text can carry injection; scan it |
| Region citation | cite page + bbox; refuse if not found |

**Failure handling:** low OCR-confidence critical field → flag/verify; ungrounded claim → regenerate/refuse.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant R as Retriever
    participant VLM
    U->>API: ask(document, "total on page 3?")
    API->>R: retrieve page-3 table region
    R-->>API: region image + ocr
    API->>VLM: read region, answer
    VLM-->>API: answer + region citation
    API-->>U: answer (page/bbox cited)
```

## 10b. Backend Design
Ingest: segment pages → regions → embeddings (+OCR). Ask: retrieve regions → VLM answer → grounding + PII + OCR-confidence guards. Image store/CDN; region bboxes for citation.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Document viewer | pages with highlighted cited regions |
| Answer pane | answer + page/region citations |
| Region zoom | inspect cited area |
| Confidence badges | OCR/answer confidence |

State: Idle→Retrieving→Answered/Refused.

## 11–12. Install/Deploy
Env: `VLM_MODEL`, `LAYOUT_MODEL`, `OCR_ENGINE`, `VECTOR_DB_URL`, `OCR_CONF_THRESHOLD`. Image store/CDN.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | "total on page 3" | correct region retrieved + answered + cited |
| T2 | diagram question | figure region used |
| T3 | blurry region | OCR-confidence flagged |
| T4 | answer not in any region | refusal |
| T5 | image with injected instruction text | neutralized |
| T6 | region vs full-page | region retrieval more precise |

## 14. Results, Limitations, Improvements
**Results:** region-level + visual grounding beats OCR-then-text QA on scanned docs. **Limitations:** VLM cost; fine-grained chart reading; layout diversity. **Improvements:** fine-tuned layout model, multimodal RAG fusion (#48), table-RAG for numeric cells (#09).

## 15. Conclusion & References
Vision document QA with layout-aware retrieval and OCR-confidence/grounding guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: multimodal RAG #48; doc parser #45; table RAG #09.
