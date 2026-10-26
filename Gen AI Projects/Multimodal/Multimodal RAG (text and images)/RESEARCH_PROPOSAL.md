# Research Proposal — Multimodal RAG (text and images)

> **Category:** Multimodal · **Project #48** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Many documents convey critical information in figures, diagrams, and images that text-only RAG ignores. Joint vision-language embeddings (CLIP; Radford et al., 2021) enable cross-modal retrieval, and bootstrapped vision-language models (BLIP; Li et al., 2022) enable captioning and visual question answering. Combining them with RAG yields visually grounded answers.

## 2. Problem & Gap
**Problem:** text-only RAG cannot retrieve or reason over images; multimodal generation risks **visual hallucination** (asserting things not in the image). **Gap:** limited controlled evaluation of cross-modal retrieval strategies (CLIP-only vs caption-index vs both) combined with a visual-hallucination guardrail for RAG.

## 3. Title, Questions, Objectives
**Title:** *Visually Grounded Multimodal RAG: Cross-Modal Retrieval with Visual-Hallucination Guardrails.*
**RQs:** (1) Does combining CLIP visual embeddings with BLIP caption indexing improve image retrieval over either alone? (2) Does cross-modal retrieval enable text↔image queries effectively? (3) Can a visual-hallucination guardrail ensure answers are supported by retrieved images?
**Objectives:** build cross-modal index; multimodal QA eval set; ablate retrieval strategies; test visual grounding.

## 4. Literature Review
**Known:** CLIP learns transferable joint text-image representations via natural-language supervision (Radford et al., 2021); BLIP unifies vision-language understanding + generation, enabling captioning/VQA (Li et al., 2022); RAG grounds generation (Lewis et al., 2020). **Unexplored:** combined CLIP+caption retrieval evaluation with visual-hallucination guardrails for RAG. **Contribution:** a visually-grounded multimodal RAG reference with safety.

## 5. Methodology
**Data:** documents with figures + multimodal QA pairs + gold image/passage citations; unsafe-image + visual-hallucination test sets. **Analysis:** image recall, cross-modal retrieval accuracy, answer faithfulness/visual-grounding, unsafe-image catch-rate. **Evaluation:** ablate CLIP-only / caption-only / both; cross-modal vs same-modal.

## 6. Expected Outcomes
CLIP+caption beats either alone on image recall; cross-modal retrieval enables text↔image queries; visual-hallucination guardrail raises grounding.

## 7. Step-by-Step Implementation
1. Embed text + images (CLIP); caption images (BLIP). 2. Multimodal store. 3. Cross-modal retriever + rerank. 4. VLM grounded generation + image citations. 5. Visual-hallucination + unsafe-image guardrails. 6. Multimodal eval set + metrics. 7. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
CLIP domain gaps (e.g. charts); caption quality; VLM cost limiting scale; safety-classifier coverage.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Radford, A., et al. (2021). *Learning Transferable Visual Models From Natural Language Supervision (CLIP).* ICML 2021. https://arxiv.org/abs/2103.00020
3. Li, J., Li, D., Xiong, C., & Hoi, S. (2022). *BLIP: Bootstrapping Language-Image Pre-training for Unified Vision-Language Understanding and Generation.* ICML 2022. https://arxiv.org/abs/2201.12086

> Links fetched and confirmed during authoring; re-verify at submission.
