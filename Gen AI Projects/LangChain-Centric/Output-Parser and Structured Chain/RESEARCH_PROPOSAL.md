# Research Proposal — Output-Parser and Structured Chain

> **Category:** LangChain-Centric · **Project #18** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Programs that consume LLM output need reliable structure. Free-text generation is unparseable and unsafe for automation; schema-constrained output (via parsers, repair, or native function calling) makes LLMs composable with software. This is foundational for extraction, agents, and APIs.

## 2. Problem & Gap
**Problem:** LLMs emit malformed or schema-violating output, breaking downstream systems. **Gap:** controlled comparison of structured-output methods (text+parser vs auto-fix vs native function calling) on valid-output rate, token cost, and grounded-extraction correctness.

## 3. Title, Questions, Objectives
**Title:** *Reliable Structured Output from LLMs: Parsers, Repair Loops, and Function Calling.*
**RQs:** (1) Which method yields the highest schema-valid rate at lowest cost? (2) Does bounded auto-fix recover malformed output effectively? (3) In grounded extraction, can a hallucination guard ensure values come from source?
**Objectives:** build structured-output pipeline; schema suite; ablate methods; grounded-extraction test.

## 4. Literature Review
**Known:** program-aided approaches show value in constraining LLM output to executable/typed forms (PAL; Gao et al., 2022); structured reasoning improves reliability (Chain-of-Thought; Wei et al., 2022). **Unexplored:** head-to-head structured-output-method comparison with grounding. **Contribution:** a structured-output reliability reference.

## 5. Methodology
**Data:** extraction tasks with target schemas + source texts; malformed-output injection. **Analysis:** valid-output rate, repairs needed, tokens, grounded-extraction accuracy. **Evaluation:** ablate parser/auto-fix/function-calling; few-shot on/off.

## 6. Expected Outcomes
Function calling + validation reaches near-100% validity; auto-fix recovers residual; hallucination guard raises grounded accuracy.

## 7. Step-by-Step Implementation
1. Pydantic schema registry. 2. Text-parser, auto-fix, function-calling paths. 3. Validation + bounded repair + grounding guard. 4. Schema/extraction suite. 5. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Schema complexity; model-version differences in function calling; task specificity.

## 9. References (verified)
1. Wei, J., et al. (2022). *Chain-of-Thought Prompting Elicits Reasoning in Large Language Models.* NeurIPS 2022. https://arxiv.org/abs/2201.11903
2. Gao, L., et al. (2022). *PAL: Program-aided Language Models.* https://arxiv.org/abs/2211.10435

> Links fetched and confirmed during authoring; re-verify at submission.
