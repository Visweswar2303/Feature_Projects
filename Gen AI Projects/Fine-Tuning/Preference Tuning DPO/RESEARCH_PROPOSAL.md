# Research Proposal — Preference Tuning (DPO)

> **Category:** Fine-Tuning · **Project #22** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Aligning models to human preferences improves helpfulness and reduces undesired behavior. Classic RLHF uses a reward model + RL and is complex/unstable (Ouyang et al., 2022). DPO reframes alignment as a simple classification-style objective on preference pairs, treating the LM as its own reward model (Rafailov et al., 2023) — simpler and more stable.

## 2. Problem & Gap
**Problem:** preference tuning is sensitive to data bias and reward hacking (length, sycophancy), and RLHF is hard to run. **Gap:** reproducible DPO study tying preference-data bias and β to win-rate and reward-hacking, with safety retention.

## 3. Title, Questions, Objectives
**Title:** *Stable Preference Alignment with DPO: Data Bias, β Sensitivity, and Reward Hacking.*
**RQs:** (1) Does DPO improve pairwise win-rate over the SFT base? (2) How do preference-data bias and β affect outcomes? (3) Can we detect/mitigate reward hacking (verbosity/sycophancy)?
**Objectives:** build DPO pipeline; preference set with controlled biases; measure win-rate, hacking, safety.

## 4. Literature Review
**Known:** RLHF aligns models via reward modeling + RL (Ouyang et al., 2022); DPO achieves comparable alignment without an explicit reward model or RL loop, more simply and stably (Rafailov et al., 2023). **Unexplored:** controlled bias/β/reward-hacking characterization with safety retention. **Contribution:** a DPO reference with bias + hacking guardrails.

## 5. Methodology
**Data:** preference pairs (incl. deliberately length-biased subset); safety probes. **Analysis:** pairwise win-rate (LLM-judge, reuse #40), length/sycophancy metrics, safety-retention. **Evaluation:** ablate β, data balance.

## 6. Expected Outcomes
DPO raises win-rate; biased data induces reward hacking that guardrails detect; β trades alignment vs drift.

## 7. Step-by-Step Implementation
1. Collect + audit preference pairs. 2. DPO train (policy + frozen reference). 3. Win-rate eval + reward-hacking + safety checks. 4. Ablate β/bias.

## 8. Threats to Validity
Judge bias in win-rate; preference-data representativeness; β/task sensitivity.

## 9. References (verified)
1. Ouyang, L., et al. (2022). *Training Language Models to Follow Instructions with Human Feedback.* https://arxiv.org/abs/2203.02155
2. Rafailov, R., Sharma, A., Mitchell, E., Ermon, S., Manning, C. D., & Finn, C. (2023). *Direct Preference Optimization: Your Language Model is Secretly a Reward Model.* NeurIPS 2023. https://arxiv.org/abs/2305.18290

> Links fetched and confirmed during authoring; re-verify at submission.
