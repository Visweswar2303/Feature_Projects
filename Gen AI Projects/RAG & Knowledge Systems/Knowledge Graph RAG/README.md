# Knowledge Graph RAG

> **Category:** RAG & Knowledge Systems · **Project #05** · slug `kg-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** RAG that retrieves over a **knowledge graph** (entities + relations) and/or a hybrid of graph + vector, enabling **multi-hop** and **global** questions that flat-chunk RAG cannot answer ("How are X and Y connected?", "Summarize all themes across the corpus").
**Problem:** flat RAG retrieves isolated passages and fails on questions needing relationships or whole-corpus synthesis (Edge et al., 2024). **Objectives:** multi-hop accuracy, entity-level access control, relation faithfulness.
**Use cases:** enterprise entity Q&A, compliance ("who approved what"), investigative analysis, corpus-wide summarization.

## 2. Requirements
**Functional:** build a KG from documents (entity + relation extraction); store graph + vectors; retrieve subgraphs for a query; community/global summaries (GraphRAG-style); grounded answers with entity/relation citations. **Non-functional:** scalable graph store; relation faithfulness checks; entity-level ACL.

## 3. Architecture
```mermaid
flowchart TB
    subgraph Build[Graph construction - offline]
        D[Docs] --> EE[Entity + relation extraction LLM]
        EE --> G[(Graph store)]
        EE --> CMT[Community detection + summaries]
        D --> CK[Chunk + embed] --> VDB[(Vector store)]
    end
    subgraph Query
        Q[Question] --> EL[Entity linking]
        EL --> GR[Graph traversal / subgraph]
        GR --> G
        Q --> VR[Vector retrieval]
        VR --> VDB
        GR --> FUSE[Combine graph facts + passages]
        VR --> FUSE
        FUSE --> GEN[Grounded answer]
        GEN --> OG[Guardrails]
    end
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Entity/relation extractor | LLM extracts (entity, relation, entity) triples + descriptions |
| Graph store | persist nodes/edges with properties + provenance |
| Community detector | cluster graph; generate community summaries (global queries) |
| Entity linker | map query mentions → graph nodes |
| Graph retriever | traverse k-hop neighborhood / subgraph extraction |
| Vector retriever | passage retrieval (hybrid with graph) |
| Fuser | merge graph triples + passages into context |
| Guardrails | relation hallucination, entity ACL, grounding |

## 5. Tech Stack
Graph store (Neo4j / Memgraph) · vector store · LLM for extraction + answering · community detection (Leiden) · GraphRAG-style pipeline (Edge et al., 2024).

## 6. Data & Schema
```mermaid
erDiagram
    ENTITY ||--o{ RELATION : "subject of"
    ENTITY ||--o{ RELATION : "object of"
    ENTITY ||--o{ MENTION : "mentioned in"
    COMMUNITY ||--o{ ENTITY : contains
    ENTITY { uuid id PK; string name; string type; text description; int access_level }
    RELATION { uuid id PK; uuid subject FK; uuid object FK; string predicate; text evidence; uuid source_doc }
    MENTION { uuid id PK; uuid entity_id FK; uuid chunk_id; text span }
    COMMUNITY { uuid id PK; int level; text summary }
```
Graph: labeled property graph. Vector index over chunk + entity-description embeddings.

## 7. API
`POST /ask {question}` → `{answer, entities[], relations[], passages[], refused}`
`POST /global {question}` → community-summary-based answer (whole-corpus).
`GET /entity/{id}` → node + neighbors.

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- **Nodes** (entities: name, type, description, access_level), **edges** (relations: predicate, evidence, source doc), **community summaries** (hierarchical), and **chunks** (vector).
- Two retrieval modes: **local** (entity-centered subgraph) and **global** (community summaries → map-reduce), per GraphRAG (Edge et al., 2024).
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Entity linking | ground query mentions to nodes |
| k-hop traversal / subgraph extraction | gather connected facts for multi-hop |
| Community detection + summaries | answer global/thematic questions |
| Vector retrieval | passages for detail/grounding |
| Hybrid fuse | combine triples + passages (RRF-style on mixed evidence) |
### 8.3 Local vs global
```mermaid
flowchart TD
    Q[Question] --> C{Local or global?}
    C -->|specific entities| L[Link entities → k-hop subgraph → passages]
    C -->|thematic/whole-corpus| Gl[Map over community summaries → reduce]
    L --> A[Answer]
    Gl --> A
```
### 8.4 Shape of retrieved evidence
```jsonc
{ "entities":[{"id":"e_1","name":"Acme Corp","type":"Org","access_level":2}],
  "relations":[{"predicate":"acquired","subject":"e_1","object":"e_7",
                "evidence":"...","source_doc":"d_3"}],
  "passages":[{"chunk_id":"c_9","content":"...","score":0.81}] }
```
### 8.5 Ablation
graph-only vs vector-only vs hybrid on multi-hop set; k-hop depth; community level; extraction-quality impact on answer accuracy.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[Injection scan]
    I1 --> I2[Entity-level ACL - filter nodes/edges by access_level]
    I2 --> PIPE[Traverse + Retrieve + Generate]
    PIPE --> O1[Relation-hallucination check - every stated relation must exist as an edge w/ evidence]
    O1 --> O2[Grounding vs passages/evidence]
    O2 --> O3[Citation: entity+relation+source]
    O3 --> O4[Refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Entity-level ACL | traversal/retrieval excludes nodes/edges above user access_level (non-bypassable) |
| Relation-hallucination check | answer may only assert relations present as edges with evidence; invented relations rejected |
| Grounding | claims trace to edge-evidence or passages |
| Extraction provenance | every triple keeps `source_doc` for citation + audit |
| Refusal gate | no linking/path found → refuse |

**Failure handling:** no entity link → fall back to vector RAG (flagged); invented relation → regenerate/strip.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant EL as Entity Linker
    participant G as Graph
    participant V as Vector
    participant LLM
    U->>API: /ask("How is Acme connected to Beta?")
    API->>EL: link entities
    EL->>G: k-hop subgraph(Acme, Beta)
    G-->>API: path + evidence
    API->>V: passages for grounding
    V-->>API: chunks
    API->>LLM: answer from subgraph + passages
    LLM-->>API: answer + entity/relation citations
    API-->>U: grounded multi-hop answer
```

## 10b. Backend Design
Offline graph-build pipeline (extraction → graph store → community summaries) as batch jobs; online Ask Service queries graph + vector. Provenance stored per triple. Graph store replicated; extraction cost-bounded.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Graph explorer | visualize entities/relations, click to expand neighbors |
| Answer pane | answer with entity + relation + source citations |
| Local/global toggle | specific vs whole-corpus question mode |
| Path viewer | show the multi-hop path that justified the answer |

Frontend↔backend: `/ask`, `/global`, `/entity/{id}`; render subgraph + path. State: Idle→Linking→Traversing→Answered/Refused.

## 11–12. Install/Deploy
Env: `GRAPH_DB_URL`, `VECTOR_DB_URL`, `EXTRACTION_LLM`, `KHOP_DEPTH`, `COMMUNITY_LEVEL`. Build pipeline as batch; Ask Service replicas.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | multi-hop "how is X connected to Y" | correct path + evidence |
| T2 | global "main themes across corpus" | community-summary answer |
| T3 | asserted relation not in graph | relation-hallucination guard rejects |
| T4 | entity above user's access | excluded; no leak |
| T5 | unlinkable entity | fallback to vector RAG, flagged |
| T6 | graph-only vs hybrid | hybrid best on multi-hop |

## 14. Results, Limitations, Improvements
**Results:** graph/hybrid beats flat RAG on multi-hop and global questions. **Limitations:** extraction quality bounds accuracy; graph-build cost; schema drift. **Improvements:** better extraction (fine-tuned #21), corrective retrieval (#29), incremental graph updates.

## 15. Conclusion & References
Graph-augmented RAG for multi-hop and global questions with relation-faithfulness and entity-level ACL guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: vector retrieval #02; extraction tuning #21; adaptive retrieval #29.
