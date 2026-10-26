# Research Proposal — Document Chains Comparison

> **Category:** LangChain-Centric · **Project #15** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Combining multiple documents into a single answer/summary is a core RAG/summarization step. Strategies (stuff, map-reduce, refine, map-rerank) trade quality, token cost, and latency, and interact with the model's long-context limitations (Liu et al., 2023). Picking the right one materially affects cost and fidelity.

## 2. Problem & Gap
**Problem:** combine strategies are chosen by habit, not evidence. **Gap:** controlled comparison across document counts measuring quality/tokens/latency plus faithfulness and overflow handling.

## 3. Title, Questions, Objectives
**Title:** *Combining Documents in LLM Pipelines: A Controlled Comparison of Stuff, Map-Reduce, Refine, and Map-Rerank.*
**RQs:** (1) How do the four strategies compare on quality/tokens/latency as document count grows? (2) When does context overflow force a strategy switch? (3) Which best preserves faithfulness?
**Objectives:** implement all four; multi-doc summarization/QA set; ablate across n_docs.

## 4. Literature Review
**Known:** LLMs underuse mid-context content, so flat "stuffing" degrades with length (Liu et al., 2023); RAG composes retrieved evidence into generation (Lewis et al., 2020). **Unexplored:** head-to-head combine-strategy study with cost/faithfulness accounting. **Contribution:** an evidence-based strategy-selection guide.

## 5. Methodology
**Data:** multi-document summarization/QA with references. **Analysis:** quality (faithfulness/accuracy), tokens, latency, LLM calls vs n_docs. **Evaluation:** A/B all four strategies.

## 6. Expected Outcomes
Stuff best when within window; map-reduce scales; refine high-quality/slow; map-rerank strong for extractive QA.

## 7. Step-by-Step Implementation
1. Implement four chains + stats. 2. Overflow router. 3. Faithfulness guard. 4. Multi-doc eval set. 5. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Quality-metric subjectivity; corpus specificity; model-version effects.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Liu, N. F., et al. (2023). *Lost in the Middle: How Language Models Use Long Contexts.* https://arxiv.org/abs/2307.03172

> Links fetched and confirmed during authoring; re-verify at submission.
