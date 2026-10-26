# Research Proposal — Collaborative Writing Crew

> **Category:** Multi-Agent Systems · **Project #37** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Producing polished, verified documents benefits from role specialization: research, drafting, editing, and fact-checking. Encoding standard operating procedures into a multi-agent pipeline improves coherence and reduces cascading errors (MetaGPT; Hong et al., 2023), while RAG grounds the content in sources (Lewis et al., 2020).

## 2. Problem & Gap
**Problem:** single-agent writing hallucinates and lacks verification. **Gap:** controlled study of a role-pipeline crew with a fact-check gate on document quality and hallucination, including per-claim verification retrieval.

## 3. Title, Questions, Objectives
**Title:** *Role-Specialized Writing Crews with a Fact-Check Gate for Grounded Document Generation.*
**RQs:** (1) Does a research→write→edit→fact-check crew improve quality/faithfulness vs single-agent? (2) Does the fact-check gate reduce hallucinated claims? (3) Does per-claim verification retrieval reliably catch unsupported statements?
**Objectives:** build crew; writing benchmark; ablate crew vs single, gate on/off.

## 4. Literature Review
**Known:** MetaGPT encodes SOPs into multi-agent collaboration to reduce errors (Hong et al., 2023); RAG grounds generation (Lewis et al., 2020). **Unexplored:** fact-check-gated writing crew with per-claim verification. **Contribution:** a grounded collaborative-writing reference.

## 5. Methodology
**Data:** topics with source corpora + reference facts. **Analysis:** document quality, hallucination rate, citation correctness, revisions. **Evaluation:** crew vs single-agent; fact-check gate on/off.

## 6. Expected Outcomes
Crew + fact-check gate reduces hallucination and improves quality vs single-agent.

## 7. Step-by-Step Implementation
1. Role agents (LangGraph). 2. Research + verification retrieval. 3. Fact-check gate + citation/plagiarism guards. 4. Benchmark + ablations.

## 8. Threats to Validity
Fact-checker reliability; cost; quality-metric subjectivity.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Hong, S., Zhuge, M., Chen, J., Zheng, X., Cheng, Y., Zhang, C., Wang, J., Wang, Z., Yau, S. K. S., Lin, Z., Zhou, L., Ran, C., Xiao, L., Wu, C., & Schmidhuber, J. (2023). *MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework.* https://arxiv.org/abs/2308.00352

> Links fetched and confirmed during authoring; re-verify at submission.
