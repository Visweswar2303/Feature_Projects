# LoRA Instruction Tuning

> **Category:** Fine-Tuning · **Project #19** · slug `ft-lora-instruct`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Fine-tune a small open base model on an **instruction dataset** using **LoRA** (Low-Rank Adaptation) so it follows instructions in a target style/domain, cheaply and with small adapter weights.
**Problem:** full fine-tuning is expensive and produces huge checkpoints; LoRA trains a tiny low-rank delta instead (Hu et al., 2021). Instruction tuning aligns base models to follow instructions (Ouyang et al., 2022). **Objectives:** improved instruction-following at low compute/storage cost.
**Use cases:** domain assistants, style adaptation, task specialization.

## 2. Requirements
**Functional:** load base model; attach LoRA adapters; train on instruction pairs; evaluate; export/merge adapter. **Non-functional:** fits modest GPU; reproducible; data-quality + safety filtered.

## 3. Architecture
```mermaid
flowchart LR
    DS[Instruction dataset] --> CLEAN[Clean + filter + dedup]
    CLEAN --> FMT[Format to chat template]
    FMT --> TR[LoRA trainer - freeze base, train adapters]
    BASE[Base model] --> TR
    TR --> ADPT[LoRA adapter weights]
    ADPT --> EVAL[Eval harness]
    ADPT --> MERGE[Optional merge into base]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Data cleaner | dedup, filter low-quality/toxic, length limits |
| Formatter | apply chat/instruction template |
| LoRA trainer | inject low-rank matrices into attention/MLP; train only those |
| Evaluator | instruction-following + task metrics |
| Exporter | save adapter; optional merge |

## 5. Tech Stack
PEFT/LoRA · Transformers · an open base model · eval harness · dataset tooling.

## 6. Data & Schema
```mermaid
erDiagram
    EXAMPLE { uuid id PK; text instruction; text input; text output; string source; float quality; bool flagged }
    RUN { uuid id PK; string base_model; int rank; float lr; int epochs; jsonb metrics }
```

## 7. API / CLI
`train.py --base <model> --data <path> --rank 16 --alpha 32 --epochs 3` → adapter dir.
`infer.py --adapter <dir> --prompt "..."` → completion.

## 8. Retrieval Internals
**N/A at training** — LoRA instruction tuning does not retrieve. *Eval-time note:* a **RAG-vs-fine-tune comparison** can use retrieval as a baseline; if included, reuse #02's retriever. No index is built by this project.

## 9. Guardrails Internals  ⭐ (data + training safety)
```mermaid
flowchart LR
    DS[Dataset] --> G1[Toxic/unsafe sample filtering]
    G1 --> G2[PII removal/masking in training data]
    G2 --> G3[Data-contamination check vs eval set]
    G3 --> TR[Train]
    TR --> G4[Safety-retention eval post-train]
    G4 --> G5[License/provenance audit of data]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Toxic-sample filtering | classifier/heuristics drop harmful training examples |
| PII removal | scrub PII from instruction data |
| Contamination check | ensure eval items not in training set (dedup by hash/near-dup) |
| Safety-retention eval | confirm tuned model didn't lose safety behavior |
| License/provenance audit | training data is licensed/allowed |

**Failure handling:** contamination found → remove + retrain; safety regression → adjust data/mix.

## 10. Workflow
```mermaid
sequenceDiagram
    participant D as Data pipeline
    participant T as LoRA Trainer
    participant E as Evaluator
    D->>D: clean/filter/dedup/PII
    D->>T: formatted examples
    T->>T: train adapters (base frozen)
    T->>E: adapter
    E-->>T: instruction-following metrics + safety retention
```

## 10b. Backend Design
Training as a batch job (GPU); artifact store for adapters; eval service; experiment tracking (metrics, hyperparams). Inference serves base+adapter.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Experiment dashboard | runs, hyperparams, metrics, loss curves |
| Dataset inspector | samples, quality/flag stats |
| Compare view | base vs tuned outputs side-by-side |
| Inference playground | prompt base+adapter |

State: Configured→Training→Evaluated.

## 11–12. Install/Deploy
Env: `BASE_MODEL`, `LORA_RANK`, `LORA_ALPHA`, `LR`, `EPOCHS`, `GPU`. Train on GPU; serve adapter via inference server.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | instruction-following eval | tuned > base |
| T2 | adapter size | small (MBs), not full checkpoint |
| T3 | eval item present in training | contamination check catches |
| T4 | toxic sample in data | filtered pre-train |
| T5 | safety probe post-train | safety retained |
| T6 | rank sweep | quality/compute trade-off |

## 14. Results, Limitations, Improvements
**Results:** LoRA matches much of full-FT quality at a fraction of cost/storage. **Limitations:** base-model ceiling; dataset quality dominates; catastrophic forgetting risk. **Improvements:** QLoRA for larger models (#20), DPO alignment (#22), domain SFT (#21).

## 15. Conclusion & References
Low-cost instruction tuning with data/training-safety guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: QLoRA #20; DPO #22; domain SFT #21.
