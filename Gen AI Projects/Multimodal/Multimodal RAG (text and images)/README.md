# Multimodal RAG (text and images)

> **Category:** Multimodal · **Project #48** · slug `mm-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** RAG over **text + images** — retrieve relevant images and passages for a query and answer with **visual grounding** ("which diagram shows the architecture?", "what does this chart indicate?").
**Problem:** text-only RAG ignores figures, diagrams, screenshots, and photos that carry the answer. **Objectives:** cross-modal retrieval, visually-grounded answers, unsafe-image + visual-hallucination guardrails.
**Use cases:** technical manuals with diagrams, product catalogs, medical/scientific figures, slide decks.

## 2. Requirements
**Functional:** ingest text + images (+ captions); embed both into a shared/aligned space; cross-modal retrieval (text→image, image→text); vision-capable generation with image citations. **Non-functional:** aligned embeddings; bounded latency; safety filtering of images.

## 3. Architecture
```mermaid
flowchart TB
    subgraph Index
        T[Text] --> TE[Text embed]
        I[Images] --> IE[Image embed - CLIP]
        I --> CAP[Caption gen - BLIP]
        CAP --> TE
        TE --> VDB[(Multimodal vector store)]
        IE --> VDB
    end
    subgraph Query
        Q[Query text or image] --> QE[Embed query]
        QE --> RET[Cross-modal retrieve]
        RET --> VDB
        RET --> VLM[Vision-language model answer]
        VLM --> OG[Guardrails: visual hallucination, unsafe image]
    end
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Text embedder | embed text chunks |
| Image embedder | embed images (CLIP; Radford et al., 2021) |
| Captioner | generate captions for images (BLIP; Li et al., 2022) to aid text retrieval |
| Multimodal store | store text + image vectors (shared or linked spaces) |
| Cross-modal retriever | text→image and image→text search |
| VLM generator | vision-language model answers grounded in retrieved text+images |
| Guardrails | unsafe-image filter, visual-hallucination check |

## 5. Tech Stack
CLIP (image/text embeddings) · BLIP (captioning/VQA) · vision-language model for answering · multimodal vector store.

## 6. Data & Schema
```mermaid
erDiagram
    ASSET ||--|| EMBEDDING : has
    ASSET ||--o| CAPTION : has
    ASSET { uuid id PK; string modality; string uri_or_text; uuid document_id; int page }
    EMBEDDING { uuid asset_id PK; vector v; string space; string model }
    CAPTION { uuid asset_id PK; text caption }
```

## 7. API
`POST /ask {query_text?, query_image?, k}` → `{answer, citations:[{modality,uri,page,snippet_or_caption}], refused}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- **Assets** are text chunks and images. Images get a CLIP embedding **and** a generated caption (embedded as text) — so an image is retrievable both by visual similarity and by its described content.
- Query may be text or an image; both embed into the aligned space.
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| CLIP joint embedding | text and image in a shared space → cross-modal similarity (Radford et al., 2021) |
| Caption-as-text index | BLIP captions let text retrieval find images (Li et al., 2022) |
| Cross-modal retrieval | text→image, image→image, image→text |
| Hybrid (caption lexical + visual) | combine caption keyword match + CLIP similarity |
| Re-rank | optionally rerank mixed-modal candidates |
### 8.3 Cross-modal flow
```mermaid
flowchart TD
    Q[Query text/image] --> E[Embed into shared space]
    E --> KT[Nearest text chunks]
    E --> KI[Nearest images]
    KT --> MIX[Mixed candidate set]
    KI --> MIX
    MIX --> RR[Rerank] --> CTX[Context: passages + images]
```
### 8.4 Shape of retrieved record
```jsonc
{ "asset_id":"a_3","modality":"image","uri":"s3://fig7.png","page":7,
  "caption":"System architecture diagram","score_clip":0.79 }
```
### 8.5 Ablation
caption-index on/off; CLIP-only vs caption-only vs both; cross-modal vs same-modal retrieval; rerank effect.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan - incl. text in images/OCR]
    I1 --> I2[Unsafe-image filter on query image]
    I2 --> PIPE[Retrieve + VLM answer]
    PIPE --> O1[Unsafe-image filter on retrieved images]
    O1 --> O2[Visual-hallucination check - claims must match retrieved image content]
    O2 --> O3[Image + passage citations]
    O3 --> O4[Refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Visual hallucination** | answer's claims about an image must be supported by that image (VLM verification/VQA cross-check), not invented |
| Unsafe-image filter | safety classifier on query + retrieved images |
| Injection via images | OCR text in images can carry injection; scan it |
| Grounding + citation | cite the specific image/passage used |
| Refusal | no relevant asset → refuse |

**Failure handling:** visual claim unsupported → regenerate/flag; unsafe image → block; low cross-modal score → refuse.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant R as Cross-modal Retriever
    participant VLM
    U->>API: /ask("which diagram shows the architecture?")
    API->>R: embed query → retrieve text+images
    R-->>API: candidate passages + images
    API->>VLM: answer grounded in retrieved assets
    VLM-->>API: answer + image/passage citations
    API->>API: visual-hallucination + safety checks
    API-->>U: grounded multimodal answer
```

## 10b. Backend Design
Ingest embeds text + images (CLIP) and generates captions (BLIP); stores both. Ask Service embeds query, retrieves cross-modal, calls VLM, runs safety + hallucination checks. Image storage + CDN; safety classifier in path.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Query box (+ image upload) | text or image query |
| Answer + image thumbnails | answer with the cited images shown inline |
| Asset viewer | open full image / passage with caption |
| Modality filter | restrict to text/images |

Frontend↔backend: `/ask` with text and/or image; render image citations. State: Idle→Embedding→Retrieving→Answered/Refused.

## 11–12. Install/Deploy
Env: `CLIP_MODEL`, `CAPTION_MODEL`, `VLM_MODEL`, `IMAGE_SAFETY_MODEL`, `VECTOR_DB_URL`. Ingest workers for embedding+captioning; Ask Service replicas; image store/CDN.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | "which diagram shows X" | correct image retrieved + cited |
| T2 | image query → find related text | cross-modal retrieval works |
| T3 | answer claims detail not in image | visual-hallucination guard flags |
| T4 | unsafe image in corpus/query | filtered |
| T5 | image with injected text instruction | OCR injection neutralized |
| T6 | caption-index on vs off | caption-index improves image recall from text queries |

## 14. Results, Limitations, Improvements
**Results:** cross-modal retrieval + captions beats text-only on figure/diagram questions. **Limitations:** CLIP domain gaps; fine-grained chart reading; VLM cost. **Improvements:** fine-tuned multimodal embeddings (#23 extension), chart-specific parsing (#49 Vision Doc QA), re-ranking of mixed modalities.

## 15. Conclusion & References
Text+image RAG with cross-modal retrieval and visual-hallucination/safety guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: vision doc QA #49; embeddings #23; retrieval #02.
