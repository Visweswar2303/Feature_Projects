# Research Proposal — Conversational RAG Chatbot

> **Category:** RAG & Knowledge Systems · **Project #04** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Multi-turn RAG must resolve context-dependent follow-ups before retrieval. Query rewriting for RAG improves retrieval on such queries (Ma et al., 2023), but it also interacts with conversation-memory management and multi-turn safety — an area where injected instructions can persist across turns.

## 2. Problem & Gap
**Problem:** follow-up questions fail without rewriting; naive history-stuffing causes drift, cost, PII accumulation, and multi-turn injection. **Gap:** limited controlled study combining rewrite quality, memory strategy, and multi-turn guardrails (history poisoning, PII-in-memory) in one conversational RAG system.

## 3. Title, Questions, Objectives
**Title:** *Context-Aware Conversational RAG: Query Rewriting and Safe Memory for Multi-Turn Grounded QA.*
**RQs:** (1) Does condense-question rewriting improve follow-up retrieval/answer accuracy? (2) Buffer vs summary vs vector memory — accuracy/cost/safety trade-offs? (3) Can multi-turn guardrails neutralize history-carried injection and PII accumulation?
**Objectives:** build rewrite+memory pipeline; multi-turn eval set (coreference/ellipsis + attacks); ablate rewrite and memory.

## 4. Literature Review
**Known:** query rewriting helps RAG (Ma et al., 2023); LLMs underuse mid-context info, so ordering matters (Liu et al., 2023); RAG grounds answers (Lewis et al., 2020). **Unexplored:** joint rewrite+memory+multi-turn-safety evaluation. **Contribution:** a conversational RAG reference with measured rewrite, memory, and multi-turn guardrails.

## 5. Methodology
**Data:** multi-turn dialogues with coreference/ellipsis + gold standalone queries; injection/PII turn suites. **Analysis:** follow-up retrieval accuracy, answer faithfulness, injection ASR across turns, PII-leak rate, cost. **Evaluation:** ablate rewrite on/off, memory modes, guardrails on/off.

## 6. Expected Outcomes
Rewriting improves follow-up accuracy; summary/vector memory bound cost with modest detail loss; multi-turn guardrails reduce injection/PII leakage.

## 7. Step-by-Step Implementation
1. Session store + memory manager. 2. Condense-question rewriter. 3. Hybrid retrieval (reuse #02). 4. Grounded generation + citations. 5. Multi-turn guardrails. 6. Multi-turn eval set + metrics. 7. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Rewrite-error cascades; dialogue-set representativeness; judge bias; evolving injection patterns.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Ma, X., Gong, Y., He, P., Zhao, H., & Duan, N. (2023). *Query Rewriting for Retrieval-Augmented Large Language Models.* https://arxiv.org/abs/2305.14283
3. Liu, N. F., et al. (2023). *Lost in the Middle: How Language Models Use Long Contexts.* https://arxiv.org/abs/2307.03172

> Links fetched and confirmed during authoring; re-verify at submission.
