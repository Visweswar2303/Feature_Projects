# Embedding Model Fine-Tuning

> **Category:** Fine-Tuning · **Project #23** · slug `ft-embeddings`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Fine-tune a **bi-encoder embedding model** on domain (query, positive, hard-negative) triples to boost retrieval quality for RAG. Uses Siamese/contrastive training (Sentence-BERT; Reimers & Gurevych, 2019) with **hard-negative mining** (ANCE; Xiong et al., 2020).
**Problem:** off-the-shelf embeddings underperform on specialized domains; retrieval quality caps RAG quality. **Objectives:** higher nDCG/MRR on domain retrieval via contrastive fine-tuning.
**Use cases:** improve any RAG project's retriever (#01–#10), semantic search, dedup.

## 2. Requirements
**Functional:** build training triples; mine hard negatives; contrastive train; evaluate retrieval; export encoder. **Non-functional:** train/test leakage prevention; hard-negative quality control.

## 3. Architecture
```mermaid
flowchart LR
    DATA[Query-doc pairs] --> MINE[Hard-negative mining - ANN]
    MINE --> TRIP[Triples: q, pos, hard-neg]
    TRIP --> CON[Contrastive trainer - Siamese bi-encoder]
    BASE[Base encoder] --> CON
    CON --> ENC[Fine-tuned encoder]
    ENC --> EVAL[Retrieval eval nDCG/MRR]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Pair builder | assemble (query, relevant doc) pairs |
| Hard-negative miner | retrieve near-but-wrong docs as negatives (ANCE-style) |
| Contrastive trainer | Siamese network; InfoNCE/triplet loss |
| Evaluator | nDCG, MRR, recall vs base encoder |
| Exporter | save encoder for use in retrievers |

## 5. Tech Stack
Sentence-Transformers (Reimers & Gurevych, 2019) · ANN for hard negatives (ANCE; Xiong et al., 2020) · retrieval eval (BEIR-style; Thakur et al., 2021).

## 6. Data & Schema
```mermaid
erDiagram
    TRIPLE { uuid id PK; text query; text positive; text hard_negative; string source }
    EVAL { uuid id PK; string model; float ndcg; float mrr; float recall; int n }
```

## 7. API / CLI
`mine_negatives.py --pairs <path> --topk 50` · `train_embed.py --base <enc> --triples <path>` · `eval_retrieval.py`.

## 8. Retrieval Internals  ⭐ (this project IS retrieval)
### 8.1 Retrieval data
- Training consumes **triples** (query, positive, hard-negative). Hard negatives are mined by retrieving top-k with the *current* encoder and taking high-ranked non-relevant docs — the hardest, most informative negatives.
- Output is an **encoder** that produces better embeddings for the same chunk data used by #01–#10.
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Contrastive learning (Siamese) | pull positives close, push negatives away (Reimers & Gurevych, 2019) |
| Hard-negative mining (ANCE) | mine difficult negatives via ANN to sharpen the boundary (Xiong et al., 2020) |
| InfoNCE / triplet loss | contrastive objective |
| Iterative refresh | re-mine negatives as the encoder improves |
### 8.3 Contrastive objective
```
L = -log  exp(sim(q,pos)/τ) / ( exp(sim(q,pos)/τ) + Σ_neg exp(sim(q,neg)/τ) )   # InfoNCE, temperature τ
```
### 8.4 Shape of a training triple
```jsonc
{ "query":"reset VPN token","positive":"To reset your VPN token...","hard_negative":"VPN pricing tiers..." }
```
### 8.5 Ablation
random vs hard negatives; negative count; τ; iterative re-mining — measured by nDCG/MRR/recall vs base encoder on a held-out set.

## 9. Guardrails Internals  ⭐ (retrieval-training safety)
```mermaid
flowchart LR
    DATA[Pairs] --> G1[Train/test leakage prevention - split by doc/entity]
    G1 --> G2[Hard-negative quality guard - avoid false negatives]
    G2 --> TR[Contrastive train]
    TR --> G3[Eval on untouched test set]
    G3 --> G4[PII/sensitive-text audit of training pairs]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Leakage prevention** | split by document/entity so test positives never appear in training |
| **False-negative guard** | mined "hard negatives" may actually be relevant; filter via labels/threshold to avoid training on wrong signals |
| PII audit | scrub sensitive text from training pairs |
| Eval integrity | evaluate only on held-out, un-mined data |

**Failure handling:** suspected false negatives → relabel/drop; leakage detected → re-split + retrain.

## 10. Workflow
```mermaid
sequenceDiagram
    participant M as Miner
    participant T as Contrastive Trainer
    participant E as Evaluator
    M->>M: mine hard negatives (ANN)
    M->>T: triples
    T->>T: contrastive train (InfoNCE)
    T->>E: encoder
    E-->>T: nDCG/MRR vs base
    loop improve
      T->>M: re-mine with better encoder
    end
```

## 10b. Backend Design
Mining job (ANN index) + training job + eval; iterative loop (train → re-mine). Encoder artifact feeds retrieval services (#01–#10).

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Training dashboard | loss, nDCG/MRR curves |
| Negative inspector | view mined negatives, flag false negatives |
| Retrieval compare | base vs fine-tuned on sample queries |

State: Mining→Training→Evaluated.

## 11–12. Install/Deploy
Env: `BASE_ENCODER`, `NEG_TOPK`, `TEMPERATURE`, `EPOCHS`. Export encoder → plug into retrievers.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | domain retrieval eval | fine-tuned > base (nDCG/MRR) |
| T2 | random vs hard negatives | hard negatives improve more |
| T3 | mined negative is actually relevant | false-negative guard filters |
| T4 | test positive leaked into train | leakage check catches |
| T5 | iterative re-mining | further gains |
| T6 | PII in pairs | scrubbed |

## 14. Results, Limitations, Improvements
**Results:** contrastive fine-tuning + hard negatives materially improves domain retrieval. **Limitations:** label quality; false negatives; mining cost. **Improvements:** re-ranker training (#24), larger batches/in-batch negatives, distillation from a cross-encoder.

## 15. Conclusion & References
Domain embedding fine-tuning that directly lifts RAG retrieval, with leakage + false-negative guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: feeds retrievers #01–#10; re-ranker #24; eval #39.
