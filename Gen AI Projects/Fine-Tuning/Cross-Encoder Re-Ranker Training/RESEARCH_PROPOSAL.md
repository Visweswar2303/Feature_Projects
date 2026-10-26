# Research Proposal — Cross-Encoder Re-Ranker Training

> **Category:** Fine-Tuning · **Project #24** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Two-stage retrieval — fast bi-encoder recall then precise cross-encoder re-ranking — is the dominant high-quality retrieval pattern. Cross-encoders jointly encode (query, document) for fine-grained relevance, as in late-interaction and re-ranking literature (Khattab & Zaharia, 2020); strong sentence encoders provide the first stage (Reimers & Gurevych, 2019). Training a domain reranker sharpens top-k precision for RAG.

## 2. Problem & Gap
**Problem:** first-stage retrieval is coarse; untrained rerankers transfer poorly to a domain; labels are noisy and position-biased. **Gap:** controlled study of pointwise vs pairwise reranker training with label-noise/position-bias handling and latency accounting.

## 3. Title, Questions, Objectives
**Title:** *Training Domain Cross-Encoder Re-Rankers: Objective Choice, Label Noise, and the Latency–Precision Trade-off.*
**RQs:** (1) Does a trained reranker improve nDCG/precision@k over first-stage? (2) Pointwise vs pairwise — which trains better rankings? (3) What is the quality gain per unit rerank latency?
**Objectives:** build reranker training; ranking benchmark; ablate objective/depth; noise/bias guards.

## 4. Literature Review
**Known:** cross-encoder/late-interaction re-ranking improves precision over bi-encoders (Khattab & Zaharia, 2020); bi-encoders give efficient first-stage recall (Reimers & Gurevych, 2019); retrieval quality is domain-dependent (BEIR; Thakur et al., 2021). **Unexplored:** objective × noise × latency study for domain rerankers. **Contribution:** a reranker-training reference completing two-stage retrieval.

## 5. Methodology
**Data:** graded (query, doc, label) sets; held-out ranking test. **Analysis:** nDCG@10, precision@k, rerank latency; label-noise/position-bias audits. **Evaluation:** pointwise vs pairwise; rerank depth; reranker vs none.

## 6. Expected Outcomes
Trained reranker lifts precision@k; pairwise competitive/better; clear latency–quality curve.

## 7. Step-by-Step Implementation
1. Build + denoise labels. 2. Train cross-encoder (pointwise/pairwise). 3. Integrate over first-stage (reuse #02). 4. Noise/bias/latency guards. 5. Benchmark + ablations.

## 8. Threats to Validity
Label cost/quality; domain transfer; latency measurement variance.

## 9. References (verified)
1. Khattab, O., & Zaharia, M. (2020). *ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT.* SIGIR 2020. https://arxiv.org/abs/2004.12832
2. Reimers, N., & Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.* EMNLP 2019. https://arxiv.org/abs/1908.10084
3. Thakur, N., et al. (2021). *BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of IR Models.* NeurIPS 2021. https://arxiv.org/abs/2104.08663

> Links fetched and confirmed during authoring; re-verify at submission.
