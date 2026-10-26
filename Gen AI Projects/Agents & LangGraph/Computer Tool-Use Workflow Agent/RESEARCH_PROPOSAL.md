# Research Proposal — Computer Tool-Use Workflow Agent

> **Category:** Agents & LangGraph · **Project #34** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Real business automation spans many tools/APIs with side effects, demanding reliability guarantees (idempotency, rollback) absent from naive agents. Reasoning+acting agents provide the control loop (Yao et al., 2022); planning structures long workflows (Wang et al., 2023). The research focus is **reliable, safe orchestration** of side-effecting multi-step workflows.

## 2. Problem & Gap
**Problem:** agent workflows produce partial, duplicated, or irreversible states on failure. **Gap:** controlled study of idempotency + saga-style compensation + side-effect confirmation for LLM-driven workflows, with SOP-retrieval-informed decisions.

## 3. Title, Questions, Objectives
**Title:** *Reliable Agentic Workflows: Idempotency, Compensation, and Confirmation for Side-Effecting Automation.*
**RQs:** (1) Do idempotency keys guarantee exactly-once effects under retries? (2) Does saga compensation reliably recover from mid-workflow failure? (3) Does SOP retrieval improve decision correctness?
**Objectives:** build durable workflow agent; failure-injection suite; measure correctness, duplication, rollback.

## 4. Literature Review
**Known:** ReAct enables tool-using control loops (Yao et al., 2022); plan-and-solve structures multi-step execution (Wang et al., 2023); RAG supplies procedures/context (Lewis et al., 2020). **Unexplored:** reliability-guarantee (idempotency/compensation) study for LLM workflows. **Contribution:** a reliable workflow-agent reference.

## 5. Methodology
**Data:** representative workflows + failure-injection + retry scenarios. **Analysis:** end-to-end success, duplicate-effect rate (should be 0), rollback correctness, decision accuracy. **Evaluation:** idempotency on/off; compensation on/off; SOP-retrieval on/off.

## 6. Expected Outcomes
Idempotency eliminates duplicate effects; compensation recovers failures to safe states; SOP retrieval improves decisions.

## 7. Step-by-Step Implementation
1. Durable LangGraph workflow + idempotency store. 2. Saga compensations. 3. Confirmation gates + SOP retrieval. 4. Failure-injection suite; measure.

## 8. Threats to Validity
Integration brittleness; compensation-design completeness; scenario realism.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Yao, S., et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models.* https://arxiv.org/abs/2210.03629
3. Wang, L., et al. (2023). *Plan-and-Solve Prompting.* ACL 2023. https://arxiv.org/abs/2305.04091

> Links fetched and confirmed during authoring; re-verify at submission.
