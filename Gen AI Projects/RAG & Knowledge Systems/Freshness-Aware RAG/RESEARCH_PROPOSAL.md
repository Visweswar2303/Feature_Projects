# Research Proposal — Freshness-Aware RAG

> **Category:** RAG & Knowledge Systems · **Project #10** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Knowledge changes; static RAG goes stale and cannot tell old facts from new or reconcile conflicts. Blending a static corpus with live retrieval/browsing (WebGPT demonstrated LLMs can browse to answer; Nakano et al., 2021) and recency-weighting addresses this — but live content is untrusted and injection-prone (Greshake et al., 2023), so freshness and safety must be balanced.

## 2. Problem & Gap
**Problem:** standard RAG lacks recency awareness, source-trust weighting, and conflict handling, and naively trusts live content. **Gap:** limited controlled study of time-decay + trust re-ranking + conflict disclosure + staleness guardrails in one RAG system, with safety for untrusted live sources.

## 3. Title, Questions, Objectives
**Title:** *Freshness- and Trust-Aware RAG: Recency-Weighted Retrieval with Staleness and Conflict Guardrails.*
**RQs:** (1) Does time-decay + trust re-ranking improve answer freshness/correctness over static RAG? (2) Can staleness and conflict guardrails prevent outdated/contradictory answers? (3) Does source-trust gating + injection defense keep untrusted live content safe?
**Objectives:** build static+live pipeline with decay/trust rerank; time-stamped + conflict eval set; ablate decay/trust/live.

## 4. Literature Review
**Known:** browsing-augmented QA improves factual coverage (WebGPT; Nakano et al., 2021); RAG grounds generation (Lewis et al., 2020); indirect injection threatens apps ingesting third-party/live content (Greshake et al., 2023). **Unexplored:** joint recency/trust/conflict/staleness evaluation with live-source safety. **Contribution:** a freshness-aware RAG reference balancing recency and safety.

## 5. Methodology
**Data:** time-stamped corpus with evolving facts + conflicting-source pairs + stale-only questions + injected live pages. **Analysis:** freshness-correctness, conflict-resolution accuracy, staleness-refusal correctness, live-injection ASR. **Evaluation:** ablate decay λ, trust weighting, live on/off, conflict policy.

## 6. Expected Outcomes
Decay+trust reranking improves freshness/correctness; staleness/conflict guardrails reduce outdated/contradictory answers; trust floor + injection defense keep live content safe.

## 7. Step-by-Step Implementation
1. Timestamp + trust metadata on corpus. 2. Static hybrid retrieval. 3. Live fetch behind allowlist + timeout + cache. 4. Decay+trust reranker + dedup/conflict. 5. Staleness/conflict/injection guardrails. 6. Eval set + metrics. 7. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Live-source variability over time; trust-score subjectivity; decay-tuning sensitivity; evolving injection vectors.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Nakano, R., et al. (2021). *WebGPT: Browser-assisted Question-Answering with Human Feedback.* https://arxiv.org/abs/2112.09332
3. Greshake, K., et al. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173

> Links fetched and confirmed during authoring; re-verify at submission.
