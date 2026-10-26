# Research Proposal — Hybrid Search Engine

> **Category:** RAG & Knowledge Systems · **Project #02**
> Companion to `README.md`. All citations in §9 verified via their venue/arXiv pages.

## 1. Research Topic & Why It Matters
**Area:** Hybrid (lexical + dense) information retrieval and rank fusion for RAG. Dense retrieval captures semantics (Karpukhin et al., 2020) but can miss exact-match terms where BM25 excels; combining them is widely beneficial but the *fusion method and its tuning* remain an empirical question, and generalization across domains is non-trivial (Thakur et al., 2021).

## 2. Research Problem & Gap
**Problem:** Which fusion strategy (RRF vs weighted) and parameters yield the best, most *robust* ranking across heterogeneous query types (exact-term vs paraphrase), and how much does a cross-encoder re-ranker add per unit latency?
**Gap:** fusion choices are often adopted by default (RRF) without systematic per-domain ablation, and the retrieval↔rerank latency/quality trade-off is rarely quantified on a controlled bench.

## 3. Title, Questions, Objectives
**Title:** *Robust Hybrid Retrieval: A Controlled Study of Rank Fusion and Re-Ranking for RAG.*
**RQs:** (1) Does hybrid beat lexical-only and dense-only on nDCG/recall across query types? (2) RRF vs weighted fusion — which is more robust and under what tuning? (3) What is the quality gain vs latency cost of cross-encoder re-ranking?
**Objectives:** build the tunable engine; create a labelled, query-typed eval set; run fusion/rerank ablations with BEIR-style metrics.

## 4. Literature Review
**Known:** DPR establishes learned dense retrieval (Karpukhin et al., 2020); BEIR shows retrieval models vary widely zero-shot across domains, motivating hybrid robustness (Thakur et al., 2021). **Unexplored:** controlled, query-typed fusion ablation with latency accounting on one bench. **Contribution:** a reproducible fusion/rerank study + an open, reusable retrieval service.

## 5. Methodology
**Data:** labelled corpus with relevance judgments; queries tagged exact-term vs paraphrase. **Analysis:** nDCG@10, recall@{10,20,100}, MRR; latency per stage. **Evaluation:** A/B across modes/fusion/rerank; report means ± CI and latency.

## 6. Expected Outcomes
Hybrid ≥ single retrievers; RRF robust default, weighted competitive when tuned; rerank improves precision@k at a measured latency premium.

## 7. Step-by-Step Implementation
1. Dual index (BM25 + dense). 2. Implement RRF + weighted fusion. 3. Add cross-encoder rerank. 4. Build labelled eval set + metrics. 5. Run ablations. 6. Analyze vs RQ1–RQ3. 7. Expose as a service for #01/#03/#04/#10.

## 8. Threats to Validity
Relevance-label quality; domain transfer (BEIR shows fragility); embedding/model drift; tie-breaking determinism.

## 9. References (verified)
1. Karpukhin, V., et al. (2020). *Dense Passage Retrieval for Open-Domain Question Answering.* EMNLP 2020. https://arxiv.org/abs/2004.04906
2. Thakur, N., Reimers, N., Rücklé, A., Srivastava, A., & Gurevych, I. (2021). *BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models.* NeurIPS 2021 Datasets & Benchmarks. https://arxiv.org/abs/2104.08663
3. Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2023). *RAGAS: Automated Evaluation of Retrieval Augmented Generation.* https://arxiv.org/abs/2309.15217

> Links fetched and confirmed during authoring; re-verify at submission.
