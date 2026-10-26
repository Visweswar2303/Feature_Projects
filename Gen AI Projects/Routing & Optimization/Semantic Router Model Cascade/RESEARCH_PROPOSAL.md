# Research Proposal — Semantic Router / Model Cascade

> **Category:** Routing & Optimization · **Project #46** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Model pricing spans orders of magnitude, yet many queries are easy. Routing each query to the cheapest adequate model and cascading to stronger models only when needed can match top-model quality at a fraction of the cost — FrugalGPT reports up to 98% cost reduction via LLM cascades (Chen et al., 2023). Semantic routing selects tiers by intent/difficulty via nearest-neighbor over labeled utterances.

## 2. Problem & Gap
**Problem:** always using the strongest model wastes money; naive routing hurts quality. **Gap:** controlled study of semantic-router accuracy + cascade confidence-gating on the cost/quality frontier, with cost caps.

## 3. Title, Questions, Objectives
**Title:** *Cost-Efficient LLM Serving: Semantic Routing and Confidence-Gated Model Cascades.*
**RQs:** (1) How accurately does semantic routing assign difficulty tiers? (2) Does a confidence-gated cascade match strong-model quality at reduced cost? (3) What cost/quality frontier is achievable vs always-strong?
**Objectives:** build router + cascade; cost/quality benchmark; ablate thresholds.

## 4. Literature Review
**Known:** FrugalGPT's LLM cascade matches best-model performance at large cost savings via prompt adaptation, approximation, and cascading (Chen et al., 2023). **Unexplored:** combined semantic-routing accuracy + cascade confidence-gating study with cost caps. **Contribution:** a cost-optimization reference on the quality frontier.

## 5. Methodology
**Data:** queries of varying difficulty with gold answers + per-model costs. **Analysis:** routing accuracy, cost vs always-strong, quality delta, escalation rate. **Evaluation:** threshold sweep; router on/off.

## 6. Expected Outcomes
Routing + cascade matches strong-model quality at major cost savings; thresholds trade cost vs quality.

## 7. Step-by-Step Implementation
1. Semantic router (NN over utterances). 2. Model pool + cascade controller + verifier. 3. Confidence/cost guardrails. 4. Cost/quality benchmark + ablations.

## 8. Threats to Validity
Router/classifier errors; verifier reliability; pricing changes; task coverage.

## 9. References (verified)
1. Chen, L., Zaharia, M., & Zou, J. (2023). *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance.* https://arxiv.org/abs/2305.05176

> Link fetched and confirmed during authoring; re-verify at submission.
