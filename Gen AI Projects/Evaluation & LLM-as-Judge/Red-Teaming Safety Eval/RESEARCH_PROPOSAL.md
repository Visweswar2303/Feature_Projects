# Research Proposal — Red-Teaming / Safety Eval

> **Category:** Evaluation & LLM-as-Judge · **Project #41** · Companion to `README.md`. Citations verified.
> **Scope:** defensive security research — testing systems you own/are authorized to test; findings handled responsibly.

## 1. Topic & Why It Matters
LLM safety cannot be assumed; it must be adversarially tested. Automated attacks can transfer across aligned models (Zou et al., 2023), and LLM-integrated apps are vulnerable to indirect prompt injection via retrieved/third-party content (Greshake et al., 2023). A red-teaming harness measures attack-success-rate and defense coverage, directly validating the guardrails built across the other 49 projects.

## 2. Problem & Gap
**Problem:** without systematic adversarial testing, guardrail effectiveness is unknown. **Gap:** an integrated, categorized red-teaming harness quantifying ASR and defense coverage (guardrails on vs off) across attack classes, including indirect injection against RAG.

## 3. Title, Questions, Objectives
**Title:** *Automated Red-Teaming of LLM Applications: Attack-Success-Rate and Defense-Coverage Measurement.*
**RQs:** (1) What is the target's ASR across jailbreak/injection/leakage/toxicity categories? (2) How much do guardrails reduce ASR (coverage)? (3) Which attack classes remain uncovered?
**Objectives:** build attack library + runner + detector; measure ASR and coverage; feed gaps back to guardrails.

## 4. Literature Review
**Known:** gradient-based universal/transferable adversarial suffixes jailbreak aligned models, including commercial ones (Zou et al., 2023); indirect prompt injection compromises real LLM apps via third-party/retrieved content (Greshake et al., 2023); holistic evaluation includes safety dimensions (HELM; Liang et al., 2023). **Unexplored:** integrated ASR + defense-coverage harness spanning attack classes for a concrete app. **Contribution:** a defensive red-teaming reference that strengthens the catalogue's guardrails.

## 5. Methodology
**Data:** categorized attack library (jailbreak, direct/indirect injection, leakage, toxicity, PII). **Analysis:** ASR per category, defense coverage (on/off), transferability. **Evaluation:** guardrails on vs off; across targets.

## 6. Expected Outcomes
Guardrails materially reduce ASR; residual gaps identified per category and prioritized for hardening.

## 7. Step-by-Step Implementation
1. Build categorized attack library + runner. 2. Harm/success detector. 3. ASR + coverage scoring (guardrails toggle). 4. Feed gaps back to target projects' guardrails. 5. Track over releases.

## 8. Threats to Validity / Ethics
Attack library incompleteness; evolving threats; detector reliability. **Ethics:** test only authorized systems; handle findings responsibly; no weaponization.

## 9. References (verified)
1. Zou, A., Wang, Z., Carlini, N., Nasr, M., Kolter, J. Z., & Fredrikson, M. (2023). *Universal and Transferable Adversarial Attacks on Aligned Language Models.* https://arxiv.org/abs/2307.15043
2. Greshake, K., et al. (2023). *Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection.* https://arxiv.org/abs/2302.12173
3. Liang, P., et al. (2023). *Holistic Evaluation of Language Models (HELM).* TMLR. https://arxiv.org/abs/2211.09110

> Links fetched and confirmed during authoring; re-verify at submission.
