# Research Proposal — Function-Calling Orchestrator

> **Category:** Structured Output & Extraction · **Project #44** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Routing natural language to typed functions/APIs is core to assistants and automation. With large API sets, fitting all specs in the prompt is infeasible and selection degrades; retrieving relevant tool specs first (Gorilla connects LLMs to massive APIs via retrieval; Patil et al., 2023) restores accuracy. Reliable typed calling builds on tool-use foundations (Toolformer; Schick et al., 2023).

## 2. Problem & Gap
**Problem:** function selection accuracy collapses as toolset size grows, and argument errors cause failures. **Gap:** controlled study of tool-retrieval's effect on selection accuracy and tokens at scale, with argument-validation guardrails.

## 3. Title, Questions, Objectives
**Title:** *Retrieval-Augmented Function Calling: Scaling Tool Selection with Typed-Argument Safety.*
**RQs:** (1) Does tool retrieval preserve selection accuracy and cut tokens as toolset size grows? (2) Does argument validation reduce execution failures? (3) How are missing/ambiguous params best handled?
**Objectives:** build retrieval-augmented orchestrator; scaling benchmark; ablate all-tools vs retrieved; validation.

## 4. Literature Review
**Known:** Gorilla connects LLMs to massive APIs using documentation retrieval, improving correct API calls (Patil et al., 2023); Toolformer shows LLMs can learn tool use (Schick et al., 2023). **Unexplored:** controlled scaling study of tool-retrieval + argument-validation. **Contribution:** a scalable, safe function-calling reference.

## 5. Methodology
**Data:** API specs at varying scale + NL requests with gold function/args. **Analysis:** selection accuracy vs toolset size, token cost, argument-validity, execution success. **Evaluation:** all-tools vs retrieved; top-k sweep.

## 6. Expected Outcomes
Tool retrieval holds accuracy + reduces tokens at scale; validation cuts execution failures; explicit missing-param handling beats hallucinating.

## 7. Step-by-Step Implementation
1. Typed tool registry + spec embeddings. 2. Tool retriever + selector. 3. Argument validation + missing-param + dangerous-gate. 4. Scaling benchmark + ablations.

## 8. Threats to Validity
Spec quality; request ambiguity; retrieval misses; model-version effects.

## 9. References (verified)
1. Patil, S. G., Zhang, T., Wang, X., & Gonzalez, J. E. (2023). *Gorilla: Large Language Model Connected with Massive APIs.* https://arxiv.org/abs/2305.15334
2. Schick, T., et al. (2023). *Toolformer: Language Models Can Teach Themselves to Use Tools.* https://arxiv.org/abs/2302.04761

> Links fetched and confirmed during authoring; re-verify at submission.
