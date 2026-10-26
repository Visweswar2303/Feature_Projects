# Research Proposal — Debate / Critic Multi-Agent

> **Category:** Multi-Agent Systems · **Project #36** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
A single agent rarely catches its own errors. Structured debate/critique between role-playing agents can surface flaws and improve factuality; communicative role-play agents cooperate to solve tasks (CAMEL; Li et al., 2023), and reflective self-critique improves outputs (Reflexion; Shinn et al., 2023).

## 2. Problem & Gap
**Problem:** debate can devolve into ungrounded rhetoric, sycophancy, or endless loops. **Gap:** controlled study of grounded generator–critic debate on faithfulness, with convergence control and anti-sycophancy guardrails.

## 3. Title, Questions, Objectives
**Title:** *Grounded Generator–Critic Debate for Faithful Answers.*
**RQs:** (1) Does grounded debate improve faithfulness vs single-agent? (2) Does requiring evidence for critiques reduce baseless disagreement? (3) How do round limits and anti-sycophancy affect convergence/quality?
**Objectives:** build debate system; faithfulness benchmark; ablate grounding/rounds.

## 4. Literature Review
**Known:** role-playing cooperative agents can solve tasks via structured dialogue (CAMEL; Li et al., 2023); self-reflection improves agent outputs (Reflexion; Shinn et al., 2023). **Unexplored:** grounded-critique debate with convergence/anti-sycophancy evaluation. **Contribution:** a grounded-debate reference.

## 5. Methodology
**Data:** questions with subtle errors + gold answers/evidence. **Analysis:** faithfulness/accuracy vs single-agent, rounds, baseless-critique rate, sycophancy rate. **Evaluation:** debate vs single; grounded vs ungrounded critique.

## 6. Expected Outcomes
Grounded debate improves faithfulness; evidence requirement cuts baseless critique; limits control cost.

## 7. Step-by-Step Implementation
1. Generator/critic/judge agents. 2. Evidence retriever both sides. 3. Grounding + convergence + anti-sycophancy guards. 4. Benchmark + ablations.

## 8. Threats to Validity
Judge bias; collusion/sycophancy; cost; task coverage.

## 9. References (verified)
1. Li, G., Hammoud, H. A. A. K., Itani, H., Khizbullin, D., & Ghanem, B. (2023). *CAMEL: Communicative Agents for "Mind" Exploration of Large Language Model Society.* NeurIPS 2023. https://arxiv.org/abs/2303.17760
2. Shinn, N., et al. (2023). *Reflexion: Language Agents with Verbal Reinforcement Learning.* NeurIPS 2023. https://arxiv.org/abs/2303.11366

> Links fetched and confirmed during authoring; re-verify at submission.
