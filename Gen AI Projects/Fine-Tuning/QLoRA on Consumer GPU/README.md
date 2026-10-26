# QLoRA on Consumer GPU

> **Category:** Fine-Tuning · **Project #20** · slug `ft-qlora`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Fine-tune a **large** model on a **single consumer GPU** using **QLoRA** — 4-bit NormalFloat quantization of the frozen base + LoRA adapters + paged optimizers (Dettmers et al., 2023).
**Problem:** large models don't fit in consumer VRAM for fine-tuning. QLoRA makes it feasible with minimal quality loss. **Objectives:** fine-tune a large model within limited VRAM; near-full-precision quality.
**Use cases:** cost-constrained adaptation, on-prem fine-tuning, research without a cluster.

## 2. Requirements
**Functional:** 4-bit quantize base; attach LoRA; train with paged optimizer; evaluate; dequantize/merge for serving. **Non-functional:** fit target VRAM; reproducible; data safety as in #19.

## 3. Architecture
```mermaid
flowchart LR
    BASE[Large base model] --> Q[4-bit NF4 quantize - frozen]
    DS[Dataset] --> CLEAN[Clean/filter] --> TR[QLoRA trainer]
    Q --> TR
    TR --> PO[Paged optimizer - handle VRAM spikes]
    TR --> ADPT[LoRA adapters fp16]
    ADPT --> EVAL[Eval]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Quantizer | 4-bit NF4 quantization of base weights |
| QLoRA trainer | train fp16 adapters over quantized frozen base |
| Paged optimizer | offload optimizer states to avoid OOM |
| Evaluator | quality vs full-precision baseline |
| Merger | combine adapter for serving |

## 5. Tech Stack
bitsandbytes (4-bit) · PEFT/LoRA · Transformers · a large open base model.

## 6. Data & Schema
```mermaid
erDiagram
    RUN { uuid id PK; string base_model; string quant; int rank; int vram_gb; jsonb metrics }
    EXAMPLE { uuid id PK; text instruction; text output; bool flagged }
```

## 7. API / CLI
`train_qlora.py --base <large> --bits 4 --rank 16 --data <path>` → adapter.

## 8. Retrieval Internals
**N/A at training.** Optional eval-time RAG baseline comparison only; no index built here.

## 9. Guardrails Internals  ⭐ (data + training safety)
Same safety spine as #19 (toxic filtering, PII removal, contamination check, safety-retention, license audit), plus:
```mermaid
flowchart LR
    DS[Data] --> G1[Safety filters as #19]
    G1 --> TR[QLoRA train]
    TR --> G2[Quantization-quality guard - compare vs fp baseline]
    G2 --> G3[OOM/stability guard - paged optimizer, grad checks]
```
| Extra guardrail | Mechanism |
|-----------------|-----------|
| Quantization-quality guard | verify 4-bit training didn't degrade beyond threshold vs fp16 baseline |
| Stability/OOM guard | gradient/NaN checks; paged optimizer prevents crashes |

**Failure handling:** OOM → reduce batch/seq or enable more paging; quality drop → raise rank or revisit quantization.

## 10. Workflow
```mermaid
sequenceDiagram
    participant Q as Quantizer
    participant T as QLoRA Trainer
    participant E as Evaluator
    Q->>T: 4-bit frozen base
    T->>T: train fp16 adapters (paged optimizer)
    T->>E: adapter
    E-->>T: quality vs fp baseline + VRAM used
```

## 10b. Backend Design
Single-GPU training job; VRAM monitoring; artifact store; eval against a full-precision baseline. Serving dequantizes or serves base+adapter.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Resource monitor | VRAM, throughput |
| Experiment dashboard | metrics, quant settings |
| Quality compare | QLoRA vs fp baseline |
| Playground | inference |

State: Configured→Training→Evaluated.

## 11–12. Install/Deploy
Env: `BASE_MODEL`, `QUANT_BITS=4`, `LORA_RANK`, `PAGED_OPTIM=on`, `GPU_VRAM`. Serve base+adapter.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | large model on consumer GPU | fits + trains without OOM |
| T2 | QLoRA vs fp16 quality | within small threshold |
| T3 | VRAM spike | paged optimizer prevents crash |
| T4 | safety/data checks | as #19 |
| T5 | adapter serving | works merged/un-merged |
| T6 | rank/bits sweep | quality vs VRAM trade-off |

## 14. Results, Limitations, Improvements
**Results:** large-model fine-tuning on one consumer GPU with near-fp quality. **Limitations:** slower than fp; quant edge cases; serving complexity. **Improvements:** multi-adapter serving, DPO on top (#22), distillation to smaller model (#25).

## 15. Conclusion & References
Memory-efficient large-model fine-tuning with quantization-quality guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: LoRA #19; DPO #22; distillation #25.
