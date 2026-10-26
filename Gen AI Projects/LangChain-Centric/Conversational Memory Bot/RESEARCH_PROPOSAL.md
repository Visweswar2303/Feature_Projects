# Research Proposal — Conversational Memory Bot

> **Category:** LangChain-Centric · **Project #13** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Multi-turn assistants must remember prior context without unbounded token growth or PII accumulation. Different memory strategies (buffer, summary, entity, vector) trade detail, cost, and safety. Choosing well affects coherence and spend; doing it safely affects privacy.

## 2. Problem & Gap
**Problem:** no clear, measured guidance on which memory strategy to use for which conversation profile, nor on safe memory handling. **Gap:** controlled comparison of memory strategies on coherence/cost/recall plus PII-safety and memory-poisoning defense.

## 3. Title, Questions, Objectives
**Title:** *Conversation Memory Strategies: A Controlled Comparison of Buffer, Summary, Entity, and Vector Memory.*
**RQs:** (1) Which strategy best recalls distant facts per unit token? (2) How does each scale in cost on long conversations? (3) Can PII-scrubbing and poisoning defenses secure memory without hurting recall?
**Objectives:** build pluggable memory bot; long-conversation + PII/poison suites; measure recall/cost/safety.

## 4. Literature Review
**Known:** reasoning quality depends on what context is present and how it's structured (Chain-of-Thought; Wei et al., 2022); grounding generation in retrieved content generalizes to retrieving *memory* (RAG; Lewis et al., 2020). **Unexplored:** unified memory-strategy comparison with safety. **Contribution:** a memory-strategy decision guide + safe-memory reference.

## 5. Methodology
**Data:** long dialogues with early-stated facts queried late; PII + poisoning turn suites. **Analysis:** distant-fact recall, tokens/turn, cost, PII-leak rate, poison-defense rate. **Evaluation:** ablate memory modes.

## 6. Expected Outcomes
Vector/entity recall distant facts better; summary cheapest but lossy; safety guardrails hold recall roughly constant.

## 7. Step-by-Step Implementation
1. Implement four memory modes. 2. Context builder + token cap. 3. PII scrub + poisoning defense + isolation. 4. Long-dialogue + safety suites. 5. Measure vs RQ1–RQ3.

## 8. Threats to Validity
Dialogue representativeness; summary-model quality; embedding drift.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Wei, J., et al. (2022). *Chain-of-Thought Prompting Elicits Reasoning in Large Language Models.* NeurIPS 2022. https://arxiv.org/abs/2201.11903

> Links fetched and confirmed during authoring; re-verify at submission.
