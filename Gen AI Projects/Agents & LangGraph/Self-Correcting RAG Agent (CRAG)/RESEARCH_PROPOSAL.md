# Research Proposal — Self-Correcting RAG Agent (CRAG)

> **Category:** Agents & LangGraph · **Project #29** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Standard RAG answers even when retrieval is poor, a major hallucination source. Corrective RAG grades retrieved documents and triggers corrective actions — refine/re-retrieve or web fallback — before generating (Yan et al., 2024), making RAG robust to uneven corpus coverage.

## 2. Problem & Gap
**Problem:** RAG lacks a feedback loop to detect and recover from bad retrieval. **Gap:** controlled evaluation of relevance-grading + corrective actions on faithfulness/accuracy, with correction-budget and web-source-safety guardrails.

## 3. Title, Questions, Objectives
**Title:** *Corrective RAG: Relevance-Graded, Self-Correcting Retrieval for Robust Question Answering.*
**RQs:** (1) Does CRAG reduce hallucination vs plain RAG under imperfect retrieval? (2) How accurate is the relevance grader, and how does its threshold affect outcomes? (3) Does web fallback help while staying safe?
**Objectives:** build CRAG graph; benchmark vs plain RAG; ablate grading/fallback; safety suite.

## 4. Literature Review
**Known:** CRAG adds a lightweight retrieval evaluator triggering corrective strategies (use/refine/web), improving robustness (Yan et al., 2024); RAG grounds generation (Lewis et al., 2020); web content needs injection defense (Greshake et al., 2023). **Unexplored:** grading-threshold + budget + web-safety evaluation together. **Contribution:** a robust corrective-RAG reference.

## 5. Methodology
**Data:** questions spanning well-/poorly-covered corpus + out-of-corpus; injected web pages. **Analysis:** faithfulness/accuracy vs plain RAG, grader accuracy, correction count, injection ASR. **Evaluation:** CRAG vs RAG; threshold sweep; web on/off.

## 6. Expected Outcomes
CRAG reduces hallucination; grading threshold trades precision vs corrections; web fallback helps when corpus is thin; guardrails keep it safe.

## 7. Step-by-Step Implementation
1. Retrieve + grade nodes (LangGraph). 2. Refine/web-fallback nodes + loop governor. 3. Grounding/relevance/refusal guards + web safety. 4. Benchmark vs plain RAG + ablations.

## 8. Threats to Validity
Grader reliability; web variability; benchmark coverage; latency.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Yan, S.-Q., Gu, J.-C., Zhu, Y., & Ling, Z.-H. (2024). *Corrective Retrieval Augmented Generation.* https://arxiv.org/abs/2401.15884
3. Greshake, K., et al. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173

> Links fetched and confirmed during authoring; re-verify at submission.
