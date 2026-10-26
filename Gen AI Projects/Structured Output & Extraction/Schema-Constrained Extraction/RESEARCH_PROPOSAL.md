# Research Proposal — Schema-Constrained Extraction

> **Category:** Structured Output & Extraction · **Project #43** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Turning unstructured documents into typed records is foundational for automation. LLMs extract well but produce malformed or hallucinated fields; structured/function-calling output plus validation and source-grounding make extraction trustworthy. Program-aided, constrained approaches improve reliability (PAL; Gao et al., 2022), and RAG-style grounding ties values to sources (Lewis et al., 2020).

## 2. Problem & Gap
**Problem:** extracted values may be invalid or invented, breaking downstream systems and trust. **Gap:** controlled study of grounding + confidence gating on extraction validity and hallucination, with few-shot retrieval.

## 3. Title, Questions, Objectives
**Title:** *Grounded, Schema-Constrained Information Extraction with Confidence Gating.*
**RQs:** (1) Does function-calling + validation maximize schema-valid output? (2) Does span-grounding prevent hallucinated field values? (3) Does confidence gating route uncertain fields to humans effectively?
**Objectives:** build grounded extractor; extraction benchmark; ablate grounding/few-shot/confidence.

## 4. Literature Review
**Known:** program-aided/constrained generation improves reliability (Gao et al., 2022); RAG grounds generation in sources (Lewis et al., 2020). **Unexplored:** grounding + confidence-gating evaluation for schema extraction. **Contribution:** a trustworthy extraction reference.

## 5. Methodology
**Data:** documents with gold structured records + source spans. **Analysis:** schema-valid rate, hallucinated-value rate, grounding accuracy, human-review precision. **Evaluation:** grounding on/off; few-shot on/off; function-calling vs parser.

## 6. Expected Outcomes
Function-calling + validation gives high validity; grounding eliminates invented values; confidence gating catches uncertain fields.

## 7. Step-by-Step Implementation
1. Schema registry + extractor. 2. Validation + bounded repair. 3. Span grounding + confidence gating. 4. Few-shot/section retrieval. 5. Benchmark + ablations.

## 8. Threats to Validity
Schema complexity; paraphrased-value grounding; benchmark coverage.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Gao, L., et al. (2022). *PAL: Program-aided Language Models.* https://arxiv.org/abs/2211.10435

> Links fetched and confirmed during authoring; re-verify at submission.
