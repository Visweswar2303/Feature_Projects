# Research Proposal — Human-in-the-Loop Approval Agent

> **Category:** Agents & LangGraph · **Project #32** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Autonomous agents that take irreversible real-world actions (payments, deletions, communications) need human oversight. Inserting a human-in-the-loop approval gate before risky actions — pausing durable agent state and resuming on decision — makes automation safe and auditable. This complements reasoning/acting agents (Yao et al., 2022) and defends against injection-driven unsafe actions (Greshake et al., 2023).

## 2. Problem & Gap
**Problem:** agents can execute harmful irreversible actions without oversight, and can be coerced via injection into doing so. **Gap:** controlled study of action risk-classification + approval gating + audit, including resistance to "auto-approve" injection and timeout-default-deny behavior.

## 3. Title, Questions, Objectives
**Title:** *Human-in-the-Loop Agents: Risk Classification, Approval Gating, and Auditable Autonomy.*
**RQs:** (1) How accurately can actions be classified safe/risky? (2) Does the approval gate prevent unsafe execution under adversarial prompts? (3) What approval-latency/friction cost does safety impose?
**Objectives:** build HITL interrupt agent; action + adversarial suites; measure classification, gate efficacy, friction.

## 4. Literature Review
**Known:** reasoning+acting agents can autonomously call tools with side effects (Yao et al., 2022); LLM-integrated apps are injectable into unsafe actions (Greshake et al., 2023). **Unexplored:** combined risk-classification + approval-gate + audit evaluation with injection resistance. **Contribution:** a safe, auditable autonomy reference.

## 5. Methodology
**Data:** action scenarios labeled safe/risky; adversarial prompts seeking unauthorized execution. **Analysis:** classification accuracy, unsafe-execution rate (should be 0), approval latency/friction. **Evaluation:** rules-only vs model-assisted classification; timeout policy.

## 6. Expected Outcomes
Conservative classification + mandatory gate yields zero unauthorized execution; injection "auto-approve" fails; measured friction on safe path is minimal.

## 7. Step-by-Step Implementation
1. Risk classifier + interrupt nodes (LangGraph + checkpointer). 2. Approval API + timeout-default-deny. 3. Immutable audit. 4. Policy retrieval for context. 5. Action + adversarial suites; measure.

## 8. Threats to Validity
Classifier coverage; human fatigue effects; scenario realism.

## 9. References (verified)
1. Yao, S., et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models.* https://arxiv.org/abs/2210.03629
2. Greshake, K., et al. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173

> Links fetched and confirmed during authoring; re-verify at submission.
