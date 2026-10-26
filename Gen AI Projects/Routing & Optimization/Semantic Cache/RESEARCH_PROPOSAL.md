# Research Proposal — Semantic Cache

> **Category:** Routing & Optimization · **Project #47** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Much LLM traffic is semantically repetitive (paraphrased FAQs). Exact-match caches miss paraphrases; a semantic cache retrieves the nearest past query by embedding similarity and reuses its answer — GPT Semantic Cache reports 60–69% cache-hit rates and large API-call reductions (Regmi & Pun, 2024). This cuts cost and latency but risks serving subtly-wrong or stale answers.

## 2. Problem & Gap
**Problem:** the similarity threshold trades hit-rate against serving incorrect cached answers; dynamic data makes entries stale. **Gap:** controlled study of the threshold frontier (hit-rate vs wrong-answer rate) with staleness/TTL and privacy-scoping guardrails, especially for RAG.

## 3. Title, Questions, Objectives
**Title:** *Semantic Caching for LLMs: The Hit-Rate–Correctness Frontier with Staleness and Privacy Controls.*
**RQs:** (1) How does the similarity threshold trade hit-rate vs wrong-answer rate? (2) Does TTL/content-invalidation prevent stale RAG answers? (3) Does per-user/tenant scoping prevent privacy leaks?
**Objectives:** build semantic cache; traffic benchmark; ablate threshold/TTL; privacy tests.

## 4. Literature Review
**Known:** semantic embedding caching reduces LLM cost/latency with high hit-rates (Regmi & Pun, 2024); it complements cost-reduction via cascades (FrugalGPT; Chen et al., 2023). **Unexplored:** controlled threshold-frontier + staleness + privacy study for RAG-backed caches. **Contribution:** a safe semantic-cache reference.

## 5. Methodology
**Data:** repetitive query traffic with paraphrases + gold answers; dynamic-data scenario; multi-user sensitive answers. **Analysis:** hit-rate, wrong-answer rate, cost/latency savings, stale-serve rate, cross-user leak rate. **Evaluation:** threshold sweep; TTL on/off; scoping on/off.

## 6. Expected Outcomes
A clear threshold frontier; TTL/invalidation prevents stale serves; scoping prevents leaks; large cost/latency savings on repetitive traffic.

## 7. Step-by-Step Implementation
1. Embedding + vector cache. 2. Similarity gate + store-on-miss. 3. TTL/invalidation + privacy scoping. 4. Traffic benchmark + ablations.

## 8. Threats to Validity
Threshold sensitivity; embedding-model effects; traffic representativeness; dynamic-data realism.

## 9. References (verified)
1. Regmi, S., & Pun, C. P. (2024). *GPT Semantic Cache: Reducing LLM Costs and Latency via Semantic Embedding Caching.* https://arxiv.org/abs/2411.05276
2. Chen, L., Zaharia, M., & Zou, J. (2023). *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance.* https://arxiv.org/abs/2305.05176

> Links fetched and confirmed during authoring; re-verify at submission.
