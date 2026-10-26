# Research Proposal — Distillation / Small-Model

> **Category:** Fine-Tuning · **Project #25** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Large models are costly to serve. Knowledge distillation trains a small student to mimic a large teacher, retaining much capability at a fraction of cost/latency — the approach that produced compact models like DistilBERT (Sanh et al., 2019). This enables edge deployment and high-QPS serving.

## 2. Problem & Gap
**Problem:** naive distillation can propagate teacher errors, lose safety behavior, or collapse to low-diversity outputs. **Gap:** controlled study of distillation data filtering and safety-retention, measuring the quality/cost/latency trade-off and safety drift.

## 3. Title, Questions, Objectives
**Title:** *Distilling Large Models into Cheap Students: Quality Retention, Safety Drift, and Data Filtering.*
**RQs:** (1) How much teacher quality does the student retain at what cost/latency? (2) Does teacher-output filtering improve the student? (3) Does the student retain safety behavior?
**Objectives:** build distillation pipeline; quality/cost/safety benchmark; ablate filtering and distillation mode.

## 4. Literature Review
**Known:** distillation yields smaller, faster models retaining most performance (DistilBERT; Sanh et al., 2019); instruction-tuned teachers provide strong supervision targets (Ouyang et al., 2022). **Unexplored:** filtering + safety-retention study for response/logit distillation of modern LLMs. **Contribution:** a distillation reference with data-filtering and safety guardrails.

## 5. Methodology
**Data:** teacher-generated outputs (filtered) + safety probes. **Analysis:** student quality vs teacher/base, latency, cost, safety-retention, diversity. **Evaluation:** response vs logit distillation; filtering on/off.

## 6. Expected Outcomes
Student retains most quality at far lower cost; filtering improves it; safety retention requires explicit safety data.

## 7. Step-by-Step Implementation
1. Generate teacher outputs. 2. Filter (quality/safety/dedup). 3. Train student (response/logit). 4. Quality/cost/safety eval. 5. Ablate.

## 8. Threats to Validity
Teacher error propagation; task specificity; safety-probe coverage.

## 9. References (verified)
1. Sanh, V., Debut, L., Chaumond, J., & Wolf, T. (2019). *DistilBERT, a Distilled Version of BERT: Smaller, Faster, Cheaper and Lighter.* https://arxiv.org/abs/1910.01108
2. Ouyang, L., et al. (2022). *Training Language Models to Follow Instructions with Human Feedback.* https://arxiv.org/abs/2203.02155

> Links fetched and confirmed during authoring; re-verify at submission.
