# Research Proposal — LoRA Instruction Tuning

> **Category:** Fine-Tuning · **Project #19** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Adapting LLMs to follow instructions in a domain/style is central to applied Gen AI, but full fine-tuning is costly. LoRA trains small low-rank adapters while freezing the base, drastically cutting compute and storage (Hu et al., 2021); instruction tuning with human feedback aligns models to follow instructions (Ouyang et al., 2022). Parameter-efficient instruction tuning democratizes adaptation.

## 2. Problem & Gap
**Problem:** practitioners need to know how LoRA rank/data-quality affect instruction-following, and how to keep training data safe/uncontaminated. **Gap:** controlled study tying LoRA hyperparameters and data-quality filtering to instruction-following and safety retention.

## 3. Title, Questions, Objectives
**Title:** *Parameter-Efficient Instruction Tuning: LoRA Rank, Data Quality, and Safety Retention.*
**RQs:** (1) How does LoRA rank trade off quality vs compute? (2) How much does data-quality/toxicity filtering affect outcomes? (3) Does tuning degrade safety, and can a retention eval detect it?
**Objectives:** build LoRA pipeline; instruction-following benchmark; ablate rank + data filtering; safety-retention eval.

## 4. Literature Review
**Known:** LoRA achieves near-full-FT quality with tiny trainable parameters (Hu et al., 2021); RLHF-style instruction tuning improves instruction-following and helpfulness (Ouyang et al., 2022). **Unexplored:** combined rank × data-quality × safety-retention study. **Contribution:** a reproducible parameter-efficient instruction-tuning reference with safety checks.

## 5. Methodology
**Data:** instruction dataset (filtered); held-out eval; safety-probe set. **Analysis:** instruction-following quality, compute/storage, safety-retention delta, contamination rate. **Evaluation:** ablate rank, filtering on/off.

## 6. Expected Outcomes
Moderate rank captures most quality; filtering improves outputs; retention eval catches any safety regressions.

## 7. Step-by-Step Implementation
1. Clean/filter/dedup/PII data. 2. Format to template. 3. LoRA train (base frozen). 4. Eval + safety-retention. 5. Ablate rank/filtering. 6. Export adapter.

## 8. Threats to Validity
Base-model ceiling; dataset bias; benchmark coverage; contamination subtlety.

## 9. References (verified)
1. Hu, E. J., Shen, Y., Wallis, P., Allen-Zhu, Z., Li, Y., Wang, S., Wang, L., & Chen, W. (2021). *LoRA: Low-Rank Adaptation of Large Language Models.* https://arxiv.org/abs/2106.09685
2. Ouyang, L., et al. (2022). *Training Language Models to Follow Instructions with Human Feedback (InstructGPT).* https://arxiv.org/abs/2203.02155

> Links fetched and confirmed during authoring; re-verify at submission.
