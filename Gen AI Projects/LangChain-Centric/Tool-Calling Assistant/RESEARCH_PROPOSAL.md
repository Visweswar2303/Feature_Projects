# Research Proposal — Tool-Calling Assistant

> **Category:** LangChain-Centric · **Project #12** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Tool use lets LLMs offload tasks they do poorly (arithmetic, live data, system queries) to reliable external functions. Models can even learn to call tools (Toolformer; Schick et al., 2023), and program-aided approaches offload computation to code (PAL; Gao et al., 2022). The research concern is **safe, accurate tool selection and argument filling**, since tools can have side effects.

## 2. Problem & Gap
**Problem:** tool misuse — wrong tool, malformed arguments, or dangerous actions — undermines reliability and safety. **Gap:** limited controlled study of argument-validation and dangerous-action guardrails combined with tool-selection accuracy.

## 3. Title, Questions, Objectives
**Title:** *Safe and Accurate Tool-Calling: Argument Validation and Action Gating for LLM Assistants.*
**RQs:** (1) How accurate is LLM tool selection + argument filling? (2) Does schema validation reduce execution errors? (3) Do action-gating guardrails prevent unsafe side effects without harming task success?
**Objectives:** build tool assistant; task suite; measure selection accuracy, validation catch-rate, safety.

## 4. Literature Review
**Known:** LLMs can self-teach tool use (Toolformer; Schick et al., 2023); program-aided LMs delegate computation to executed code for reliable arithmetic/logic (PAL; Gao et al., 2022). **Unexplored:** joint evaluation of tool-selection accuracy + argument validation + action safety. **Contribution:** a safe tool-calling reference with measured selection/validation/safety.

## 5. Methodology
**Data:** tasks requiring specific tools; adversarial prompts pushing dangerous actions. **Analysis:** tool-selection accuracy, argument-validity rate, dangerous-action-block rate, task success. **Evaluation:** ablate validation/gating on/off; always-retrieve vs retrieve-as-tool.

## 6. Expected Outcomes
Validation cuts execution errors; gating blocks unsafe actions while preserving success; selective retrieval cuts cost vs always-on.

## 7. Step-by-Step Implementation
1. Typed tool registry. 2. Tool-calling loop + arg validation. 3. Allowlist + dangerous-action confirmation + loop budget. 4. Task + adversarial suites. 5. Measure vs RQ1–RQ3.

## 8. Threats to Validity
Tool-set specificity; prompt sensitivity; model-version effects on selection.

## 9. References (verified)
1. Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Zettlemoyer, L., Cancedda, N., & Scialom, T. (2023). *Toolformer: Language Models Can Teach Themselves to Use Tools.* https://arxiv.org/abs/2302.04761
2. Gao, L., Madaan, A., Zhou, S., Alon, U., Liu, P., Yang, Y., Callan, J., & Neubig, G. (2022). *PAL: Program-aided Language Models.* https://arxiv.org/abs/2211.10435

> Links fetched and confirmed during authoring; re-verify at submission.
