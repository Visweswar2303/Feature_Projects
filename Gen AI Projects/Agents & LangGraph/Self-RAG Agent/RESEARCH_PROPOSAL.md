# Research Proposal — Self-RAG Agent

> **Category:** Agents & LangGraph · **Project #30** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Always-on RAG wastes retrieval and never self-verifies grounding. Self-RAG trains/prompts a model to decide **when** to retrieve, generate, and **critique** its own output via reflection, improving factuality and efficiency (Asai et al., 2023).

## 2. Problem & Gap
**Problem:** RAG retrieves indiscriminately and lacks self-assessment of support. **Gap:** controlled study of adaptive-retrieval + self-critique effects on accuracy, retrieval cost, and hallucination, with a groundedness gate.

## 3. Title, Questions, Objectives
**Title:** *Self-Reflective RAG: On-Demand Retrieval and Groundedness Self-Critique.*
**RQs:** (1) Does retrieve-or-not decision reduce retrieval calls without hurting accuracy? (2) Does support self-critique reduce hallucination? (3) How reliable is the self-critic, and how does its threshold behave?
**Objectives:** build Self-RAG graph; compare vs always/no-RAG; ablate reflection.

## 4. Literature Review
**Known:** Self-RAG learns to retrieve/generate/critique via reflection tokens, improving factuality and controllability (Asai et al., 2023); CRAG corrects poor retrieval (Yan et al., 2024); RAG grounds generation (Lewis et al., 2020). **Unexplored:** controlled cost/accuracy/hallucination study of adaptive retrieval + self-critique. **Contribution:** an efficient, self-verifying RAG reference.

## 5. Methodology
**Data:** mix of parametric-answerable + knowledge-intensive questions; unsupported-draft probes. **Analysis:** accuracy, retrieval-call rate, hallucination/support rate, critic reliability. **Evaluation:** Self-RAG vs always-RAG vs no-RAG; reflection on/off.

## 6. Expected Outcomes
Adaptive retrieval cuts calls; self-critique lowers hallucination; threshold trades caution vs recall.

## 7. Step-by-Step Implementation
1. Retrieve-decider + generator + self-critic nodes. 2. Revise/re-retrieve + loop governor. 3. Groundedness gate + refusal. 4. Benchmark + ablations.

## 8. Threats to Validity
Self-critic reliability; threshold sensitivity; benchmark coverage.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Asai, A., Wu, Z., Wang, Y., Sil, A., & Hajishirzi, H. (2023). *Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection.* https://arxiv.org/abs/2310.11511
3. Yan, S.-Q., et al. (2024). *Corrective Retrieval Augmented Generation.* https://arxiv.org/abs/2401.15884

> Links fetched and confirmed during authoring; re-verify at submission.
