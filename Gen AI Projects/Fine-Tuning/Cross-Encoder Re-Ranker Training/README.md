# Cross-Encoder Re-Ranker Training

> **Category:** Fine-Tuning · **Project #24** · slug `ft-reranker`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Train a **cross-encoder re-ranker** that jointly reads (query, document) and outputs a relevance score, reordering first-stage retrieval candidates for higher precision@k.
**Problem:** bi-encoders are fast but coarse; a cross-encoder re-ranker sharpens the top results — the second stage in the two-stage retrieval used across #01–#10.
**Objectives:** higher nDCG/precision@k on reordering; principled latency/quality trade-off.

## 2. Requirements
**Functional:** build (query, doc, label) data; train cross-encoder; integrate as reranker; evaluate. **Non-functional:** label-noise handling; position-bias audit; bounded rerank latency.

## 3. Architecture
```mermaid
flowchart LR
    DATA[Query-doc relevance labels] --> CLEAN[Label-noise filter]
    CLEAN --> TR[Cross-encoder trainer - pairwise/pointwise]
    BASE[Base model] --> TR
    TR --> RR[Re-ranker]
    RET[First-stage retriever] --> RR
    RR --> EVAL[nDCG/precision@k + latency]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Label builder | gather graded relevance (query, doc, label) |
| Noise filter | remove inconsistent/noisy labels |
| Cross-encoder trainer | pointwise (regression) or pairwise (ranking) objective |
| Integrator | wrap as reranker over first-stage candidates |
| Evaluator | ranking metrics + latency |

## 5. Tech Stack
Cross-encoder (e.g. BERT-based) training · first-stage retriever (reuse #02) · ranking eval.

## 6. Data & Schema
```mermaid
erDiagram
    RELEVANCE { uuid id PK; text query; text document; int label; string source }
    EVAL { uuid id PK; string model; float ndcg; float p_at_k; int rerank_ms }
```

## 7. API / CLI
`train_reranker.py --base <model> --labels <path> --objective pairwise` · `rerank.py --query q --candidates ...`.

## 8. Retrieval Internals  ⭐ (this project IS the rerank stage)
### 8.1 Retrieval data
- Trains on **(query, document, relevance-label)**. At inference, consumes **first-stage candidates** (from #02/#23) and **reorders** them.
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Cross-encoder scoring | joint (query, doc) attention → precise relevance |
| Pairwise ranking loss | learn relative order (chosen > rejected) |
| Pointwise regression | predict graded relevance |
| Two-stage integration | first-stage recall → rerank precision |
### 8.3 Two-stage recap
```mermaid
flowchart LR
    Q[Query] --> FS[First-stage: hybrid top-100]
    FS --> CE[Cross-encoder rerank top-k]
    CE --> OUT[Final ordering]
```
### 8.4 Shape
```jsonc
{ "query":"...","candidate":"...","score_rerank":0.94 }
```
### 8.5 Ablation
pointwise vs pairwise; rerank depth (top-n); quality gain vs added latency; reranker vs none.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    DATA[Labels] --> G1[Label-noise filter]
    G1 --> G2[Position-bias audit - annotation order effects]
    G2 --> TR[Train]
    TR --> G3[Latency budget guard on rerank depth]
    G3 --> G4[Eval on held-out, leakage-free set]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Label-noise filtering | drop inconsistent/contradictory labels |
| Position-bias audit | detect/correct bias from candidate presentation order |
| Latency budget | cap rerank depth to meet p95 |
| Leakage-free eval | test queries/docs disjoint from training |

**Failure handling:** noisy labels → relabel/drop; latency over budget → reduce top-n.

## 10. Workflow
```mermaid
sequenceDiagram
    participant D as Data
    participant T as Trainer
    participant E as Evaluator
    D->>D: build + denoise labels
    D->>T: (q, doc, label)
    T->>T: train cross-encoder
    T->>E: reranker
    E-->>T: nDCG/p@k + latency
```

## 10b. Backend Design
Training job; reranker served as a scoring endpoint consumed by retrieval services; latency-bounded rerank depth; experiment tracking.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Training dashboard | ranking metrics, loss |
| Rerank compare | before/after ordering on sample queries |
| Latency panel | rerank time vs depth |

State: Labeling→Training→Evaluated.

## 11–12. Install/Deploy
Env: `BASE_MODEL`, `OBJECTIVE` (pointwise/pairwise), `RERANK_TOPN`, `LATENCY_BUDGET_MS`. Serve as scoring endpoint.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | rerank vs no-rerank | nDCG/p@k improves |
| T2 | pairwise vs pointwise | compare ranking quality |
| T3 | noisy labels | filtered |
| T4 | position-bias in labels | audit flags |
| T5 | rerank depth sweep | quality vs latency curve |
| T6 | leakage check | test disjoint from train |

## 14. Results, Limitations, Improvements
**Results:** trained reranker lifts precision@k over first-stage alone. **Limitations:** label cost; latency; domain transfer. **Improvements:** distill cross-encoder → bi-encoder, listwise objectives, combine with fine-tuned embeddings (#23).

## 15. Conclusion & References
A trained cross-encoder reranker completing the two-stage retrieval used across the RAG projects, with label + latency guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: first-stage #02; embeddings #23; eval #39.
