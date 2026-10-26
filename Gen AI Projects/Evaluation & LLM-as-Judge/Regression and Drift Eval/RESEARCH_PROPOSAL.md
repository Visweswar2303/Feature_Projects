# Research Proposal — Regression & Drift Eval

> **Category:** Evaluation & LLM-as-Judge · **Project #42** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
LLM apps regress silently when a model, prompt, or pipeline changes, and hosted models drift over time. Golden-dataset regression testing with holistic, multi-metric evaluation (HELM; Liang et al., 2023) and calibrated judging (Zheng et al., 2023) catches regressions before deployment and detects drift after.

## 2. Problem & Gap
**Problem:** without regression gates, quality drops ship unnoticed; drift goes undetected. **Gap:** an integrated regression + drift system with flaky-test handling and retrieval-consistency checks for RAG, usable as a CI gate.

## 3. Title, Questions, Objectives
**Title:** *Golden-Set Regression and Drift Detection for LLM Applications.*
**RQs:** (1) Can golden-set regression reliably catch quality drops at chosen tolerances? (2) Does retrieval-consistency checking detect RAG regressions? (3) Can flaky-test handling keep false-alarm rates low?
**Objectives:** build regression+drift system; inject regressions; measure detection + false-alarm rates.

## 4. Literature Review
**Known:** HELM formalizes holistic, multi-metric evaluation (Liang et al., 2023); calibrated LLM judging enables automated scoring (Zheng et al., 2023). **Unexplored:** integrated regression + drift gate with retrieval-consistency and flaky handling. **Contribution:** a deployment-safety evaluation reference.

## 5. Methodology
**Data:** golden sets per task + injected regressions + longitudinal runs. **Analysis:** detection rate, false-alarm rate, drift-detection latency, retrieval-drift sensitivity. **Evaluation:** tolerance sweep; flaky-rerun on/off.

## 6. Expected Outcomes
Regression gate catches real drops with low false alarms; retrieval-consistency flags RAG regressions; drift alerts surface gradual degradation.

## 7. Step-by-Step Implementation
1. Golden-set store + runner. 2. Baseline comparator + tolerances. 3. Flaky handling + retrieval-consistency. 4. Drift tracker + alerting. 5. Inject regressions; measure.

## 8. Threats to Validity
Golden-set coverage; tolerance tuning; judge reliability; flakiness.

## 9. References (verified)
1. Liang, P., et al. (2023). *Holistic Evaluation of Language Models (HELM).* TMLR. https://arxiv.org/abs/2211.09110
2. Zheng, L., et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* NeurIPS 2023. https://arxiv.org/abs/2306.05685

> Links fetched and confirmed during authoring; re-verify at submission.
