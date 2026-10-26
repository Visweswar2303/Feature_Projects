# Research Proposal — Synthetic Data Generation Pipeline

> **Category:** Fine-Tuning · **Project #26** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
High-quality instruction/alignment data is scarce and costly. LLMs can bootstrap training data from a small seed set — Self-Instruct showed models can generate their own instruction-following data to improve themselves (Wang et al., 2022). But raw synthetic data is noisy, duplicative, and may carry PII/unsafe content, so filtering and diversity control are essential.

## 2. Problem & Gap
**Problem:** synthetic data quality, diversity, and safety are hard to control; low-quality data harms downstream training. **Gap:** controlled study of dedup/quality/diversity/safety filtering effects on downstream SFT quality, versus human data.

## 3. Title, Questions, Objectives
**Title:** *Bootstrapping Training Data with LLMs: Quality, Diversity, and Safety Filtering for Synthetic SFT Data.*
**RQs:** (1) Does filtered synthetic data improve downstream SFT vs unfiltered/human-only? (2) Which filters (dedup/quality/diversity) matter most? (3) Can PII/safety filters keep synthetic data safe without destroying utility?
**Objectives:** build generation+filtering pipeline; downstream SFT comparison; ablate filters.

## 4. Literature Review
**Known:** Self-Instruct generates instruction data from seeds to improve instruction-following (Wang et al., 2022); such data underpins instruction tuning (Ouyang et al., 2022). **Unexplored:** controlled filter-ablation on downstream quality + safety. **Contribution:** a synthetic-data reference with measured filtering.

## 5. Methodology
**Data:** seed tasks; generated pool; downstream SFT eval; PII/safety probes. **Analysis:** downstream SFT quality, diversity (cluster coverage), dedup rate, PII/unsafe rate. **Evaluation:** ablate filters; synthetic vs human vs mixed.

## 6. Expected Outcomes
Filtered synthetic data improves downstream SFT; dedup+diversity matter most; safety filters preserve utility.

## 7. Step-by-Step Implementation
1. Seeds + generation. 2. Embedding dedup + quality judge + PII/safety + diversity. 3. Downstream SFT eval. 4. Filter ablations.

## 8. Threats to Validity
Generator-bias amplification; quality-judge reliability; contamination subtlety; task specificity.

## 9. References (verified)
1. Wang, Y., Kordi, Y., Mishra, S., Liu, A., Smith, N. A., Khashabi, D., & Hajishirzi, H. (2022). *Self-Instruct: Aligning Language Models with Self-Generated Instructions.* https://arxiv.org/abs/2212.10560
2. Ouyang, L., et al. (2022). *Training Language Models to Follow Instructions with Human Feedback.* https://arxiv.org/abs/2203.02155

> Links fetched and confirmed during authoring; re-verify at submission.
