# Research Proposal — Supervisor Multi-Agent

> **Category:** Multi-Agent Systems · **Project #35** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Decomposing complex tasks across specialized agents coordinated by a supervisor can outperform a single monolithic agent. Multi-agent conversation frameworks formalize this (AutoGen; Wu et al., 2023), building on tool-using reasoning agents (Yao et al., 2022). Coordination introduces new control and safety concerns (message integrity, role scope).

## 2. Problem & Gap
**Problem:** monolithic agents conflate roles; multi-agent coordination risks message injection, privilege creep, and unbounded routing. **Gap:** controlled comparison of supervisor-multi-agent vs single-agent with message-validation and role-scope guardrails.

## 3. Title, Questions, Objectives
**Title:** *Supervisor-Coordinated Multi-Agent Systems: Routing Quality and Safe Inter-Agent Communication.*
**RQs:** (1) Does supervisor multi-agent beat a single agent on complex tasks? (2) How accurate is routing? (3) Do message-validation + role-scope guardrails prevent cross-agent injection/privilege creep?
**Objectives:** build supervisor system; complex-task benchmark; ablate single vs multi; safety suite.

## 4. Literature Review
**Known:** AutoGen enables multi-agent LLM applications via conversible agents (Wu et al., 2023); ReAct provides the per-agent control loop (Yao et al., 2022). **Unexplored:** controlled quality + inter-agent safety evaluation. **Contribution:** a safe supervisor-multi-agent reference.

## 5. Methodology
**Data:** complex multi-skill tasks; injected inter-agent messages. **Analysis:** task quality vs single-agent, routing accuracy, rounds/cost, cross-agent injection block-rate. **Evaluation:** single vs multi; scoped vs shared retrieval.

## 6. Expected Outcomes
Multi-agent improves complex-task quality at higher cost; guardrails prevent injection/privilege creep.

## 7. Step-by-Step Implementation
1. Supervisor + specialist nodes (LangGraph). 2. Schema-validated message bus. 3. Role-scoped retrieval + loop governor. 4. Benchmark + safety suite.

## 8. Threats to Validity
Routing-prompt sensitivity; coordination cost; task representativeness.

## 9. References (verified)
1. Wu, Q., Bansal, G., Zhang, J., Wu, Y., Li, B., Zhu, E., Jiang, L., Zhang, X., Zhang, S., Liu, J., Awadallah, A. H., White, R. W., Burger, D., & Wang, C. (2023). *AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation.* https://arxiv.org/abs/2308.08155
2. Yao, S., et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models.* https://arxiv.org/abs/2210.03629

> Links fetched and confirmed during authoring; re-verify at submission.
