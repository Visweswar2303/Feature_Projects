# Research Proposal — QLoRA on Consumer GPU

> **Category:** Fine-Tuning · **Project #20** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Fine-tuning large models usually requires clusters. QLoRA enables fine-tuning a large model on a single GPU by 4-bit quantizing the frozen base, training LoRA adapters, and using paged optimizers — reportedly preserving full-precision quality (Dettmers et al., 2023). This democratizes large-model adaptation.

## 2. Problem & Gap
**Problem:** VRAM limits block large-model fine-tuning for most researchers; quantization may degrade quality. **Gap:** reproducible study of QLoRA's quality vs full-precision and its VRAM/throughput envelope on consumer hardware for a chosen task.

## 3. Title, Questions, Objectives
**Title:** *Fine-Tuning Large Models on One GPU: A QLoRA Quality–Memory Study.*
**RQs:** (1) How close is QLoRA quality to fp16 LoRA/full-FT on the task? (2) What is the VRAM/throughput envelope by rank/bits/seq-length? (3) Do paged optimizers reliably prevent OOM?
**Objectives:** build QLoRA pipeline; quality + resource benchmark; ablate quant/rank.

## 4. Literature Review
**Known:** QLoRA fine-tunes quantized LLMs with 4-bit NF4 + paged optimizers at near-full quality (Dettmers et al., 2023), building on LoRA (Hu et al., 2021). **Unexplored:** task-specific reproducible quality/resource characterization on consumer GPUs. **Contribution:** a QLoRA reference + resource map.

## 5. Methodology
**Data:** instruction/task dataset (filtered). **Analysis:** task quality vs fp baseline, VRAM, throughput, stability. **Evaluation:** ablate bits/rank/seq; paged-optimizer on/off.

## 6. Expected Outcomes
QLoRA within a small quality margin of fp; clear VRAM/throughput map; paged optimizer prevents OOM.

## 7. Step-by-Step Implementation
1. 4-bit quantize base. 2. Attach adapters + paged optimizer. 3. Train with stability checks. 4. Eval vs fp baseline + resource logging. 5. Ablate.

## 8. Threats to Validity
Hardware variance; quantization edge cases; task specificity.

## 9. References (verified)
1. Dettmers, T., Pagnoni, A., Holtzman, A., & Zettlemoyer, L. (2023). *QLoRA: Efficient Finetuning of Quantized LLMs.* NeurIPS 2023. https://arxiv.org/abs/2305.14314
2. Hu, E. J., et al. (2021). *LoRA: Low-Rank Adaptation of Large Language Models.* https://arxiv.org/abs/2106.09685

> Links fetched and confirmed during authoring; re-verify at submission.
