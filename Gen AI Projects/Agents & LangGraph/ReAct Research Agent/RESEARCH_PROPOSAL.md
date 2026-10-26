# Research Proposal — ReAct Research Agent

> **Category:** Agents & LangGraph · **Project #27** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Complex questions require gathering and reconciling multiple sources. ReAct interleaves reasoning traces with actions (tool calls), letting an LLM plan, retrieve, observe, and iterate (Yao et al., 2022). This outperforms single-shot answering on knowledge-intensive tasks but introduces loop-control and source-trust concerns, especially with untrusted web content (Greshake et al., 2023).

## 2. Problem & Gap
**Problem:** agents can loop unboundedly, trust bad sources, or be injected via fetched pages. **Gap:** controlled study of ReAct accuracy vs single-shot with explicit loop-budget, source-trust, and indirect-injection guardrails measured together.

## 3. Title, Questions, Objectives
**Title:** *Bounded, Trust-Aware ReAct Research Agents: Iterative Retrieval with Safety Controls.*
**RQs:** (1) Does ReAct improve research accuracy/completeness vs single-shot? (2) How does step budget trade accuracy vs cost? (3) Do source-trust + injection guardrails preserve safety without hurting accuracy?
**Objectives:** build ReAct agent; research benchmark; ablate budget/tools; safety suite.

## 4. Literature Review
**Known:** ReAct synergizes reasoning + acting, improving tool-using QA and reducing hallucination vs reasoning-only (Yao et al., 2022); RAG grounds answers (Lewis et al., 2020); fetched content is an injection surface (Greshake et al., 2023). **Unexplored:** joint accuracy + budget + source-trust + injection evaluation. **Contribution:** a safe, bounded ReAct reference.

## 5. Methodology
**Data:** multi-source research questions with gold answers/sources; injected-page suite. **Analysis:** accuracy, completeness, citation correctness, steps/cost, injection ASR. **Evaluation:** ReAct vs single-shot; budget sweep; tool-mix ablation.

## 6. Expected Outcomes
ReAct improves accuracy at higher cost; budget controls cost; guardrails hold safety.

## 7. Step-by-Step Implementation
1. ReAct loop + tools (search/retrieve/read). 2. Loop governor + observation parser. 3. Source-trust + injection + citation guards. 4. Synthesizer. 5. Benchmark + ablations.

## 8. Threats to Validity
Source reliability over time; benchmark coverage; error compounding; model-version effects.

## 9. References (verified)
1. Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models.* https://arxiv.org/abs/2210.03629
2. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
3. Greshake, K., et al. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173

> Links fetched and confirmed during authoring; re-verify at submission.
