# Research Proposal — RAG Evaluation Harness

> **Category:** Evaluation & LLM-as-Judge · **Project #39** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
RAG systems have many tunable components; improvements can't be claimed without rigorous, automated evaluation of both retrieval and generation. Reference-light frameworks like RAGAS score faithfulness, answer relevance, and context precision/recall (Es et al., 2023); holistic evaluation emphasizes multi-metric rigor (HELM; Liang et al., 2023).

## 2. Problem & Gap
**Problem:** RAG changes are often judged anecdotally; manual eval doesn't scale and LLM judges are biased. **Gap:** an integrated harness measuring retrieval + generation with judge-bias mitigation and human calibration, usable for CI gating.

## 3. Title, Questions, Objectives
**Title:** *Automated, Bias-Controlled Evaluation of Retrieval-Augmented Generation.*
**RQs:** (1) Do automated metrics (faithfulness, context precision/recall) rank RAG variants consistently with human judgment? (2) How much do judge-bias controls change scores? (3) Are scores reproducible enough for CI gating?
**Objectives:** build harness; eval dataset with gold contexts/answers; validate against human labels; ablate bias controls.

## 4. Literature Review
**Known:** RAGAS enables reference-light RAG metrics (Es et al., 2023); HELM establishes holistic multi-metric evaluation (Liang et al., 2023); LLM judges exhibit position/verbosity/self-preference biases (Zheng et al., 2023). **Unexplored:** integrated retrieval+generation harness with calibrated, bias-controlled judging for CI. **Contribution:** a rigorous, reproducible RAG-eval reference.

## 5. Methodology
**Data:** questions + gold contexts + gold answers; human-labeled subset. **Analysis:** metric–human correlation, bias-control effect, reproducibility. **Evaluation:** across RAG variants; bias-controls on/off.

## 6. Expected Outcomes
Automated metrics correlate with human judgment; bias controls shift and stabilize scores; reproducible enough to gate CI.

## 7. Step-by-Step Implementation
1. Dataset manager. 2. Retrieval + generation scorers. 3. Judge with bias controls + human calibration. 4. Leaderboard + CI gate. 5. Validate + ablate.

## 8. Threats to Validity
Judge reliability; dataset coverage; metric-validity debates; model-version drift.

## 9. References (verified)
1. Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2023). *RAGAS: Automated Evaluation of Retrieval Augmented Generation.* https://arxiv.org/abs/2309.15217
2. Liang, P., et al. (2023). *Holistic Evaluation of Language Models (HELM).* TMLR. https://arxiv.org/abs/2211.09110
3. Zheng, L., et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* NeurIPS 2023. https://arxiv.org/abs/2306.05685

> Links fetched and confirmed during authoring; re-verify at submission.
