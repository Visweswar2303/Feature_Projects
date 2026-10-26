# Research Proposal — Embedding Model Fine-Tuning

> **Category:** Fine-Tuning · **Project #23** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Retrieval quality caps RAG quality, and off-the-shelf embeddings often underperform on specialized domains. Fine-tuning a bi-encoder with contrastive learning (Sentence-BERT; Reimers & Gurevych, 2019) and hard-negative mining (ANCE; Xiong et al., 2020) sharpens domain retrieval, directly improving every downstream RAG system.

## 2. Problem & Gap
**Problem:** generic embeddings miss domain semantics; naive random negatives yield weak training signal. **Gap:** controlled study of hard-negative mining strategy and false-negative handling on domain retrieval, with leakage control.

## 3. Title, Questions, Objectives
**Title:** *Domain Embedding Fine-Tuning with Hard-Negative Mining for Retrieval-Augmented Generation.*
**RQs:** (1) Does contrastive fine-tuning improve domain nDCG/MRR over the base encoder? (2) Do hard negatives beat random negatives, and does iterative re-mining help? (3) Does a false-negative guard improve training signal?
**Objectives:** build mining + contrastive pipeline; domain retrieval benchmark; ablate negatives; leakage/false-negative controls.

## 4. Literature Review
**Known:** Siamese BERT networks produce strong sentence embeddings via contrastive training (Reimers & Gurevych, 2019); ANCE shows globally-mined hard negatives via ANN substantially improve dense retrieval (Xiong et al., 2020); retrieval quality varies by domain (BEIR; Thakur et al., 2021). **Unexplored:** controlled false-negative handling + iterative mining on a domain. **Contribution:** a retrieval-tuning reference with safety controls.

## 5. Methodology
**Data:** domain (query, positive) pairs + mined hard negatives; held-out retrieval test. **Analysis:** nDCG@10, MRR, recall vs base; false-negative rate. **Evaluation:** random vs hard negatives; negative count; τ; iterative re-mining.

## 6. Expected Outcomes
Contrastive fine-tuning + hard negatives improves domain retrieval; iterative mining adds gains; false-negative guard improves signal.

## 7. Step-by-Step Implementation
1. Build pairs. 2. Mine hard negatives (ANN). 3. Contrastive train (InfoNCE). 4. Leakage + false-negative guards. 5. Retrieval eval + ablations. 6. Export encoder to retrievers.

## 8. Threats to Validity
Label quality; false negatives; mining cost; domain specificity.

## 9. References (verified)
1. Reimers, N., & Gurevych, I. (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.* EMNLP 2019. https://arxiv.org/abs/1908.10084
2. Xiong, L., Xiong, C., Li, Y., Tang, K.-F., Liu, J., Bennett, P., Ahmed, J., & Overwijk, A. (2020). *Approximate Nearest Neighbor Negative Contrastive Learning for Dense Text Retrieval (ANCE).* https://arxiv.org/abs/2007.00808
3. Thakur, N., Reimers, N., Rücklé, A., Srivastava, A., & Gurevych, I. (2021). *BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of IR Models.* NeurIPS 2021. https://arxiv.org/abs/2104.08663

> Links fetched and confirmed during authoring; re-verify at submission.
