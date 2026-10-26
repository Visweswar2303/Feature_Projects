# Research Proposal — Vision Document QA

> **Category:** Multimodal · **Project #49** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Scanned documents and screenshots carry information in visual layout that OCR-then-text pipelines mangle (and whose errors propagate). Reading documents visually — OCR-free (Donut; Kim et al., 2021) or with layout-aware models (LayoutLM; Xu et al., 2019) — plus region-level retrieval enables accurate QA over document images.

## 2. Problem & Gap
**Problem:** OCR errors and lost layout degrade QA over scanned documents. **Gap:** controlled comparison of region-level visual retrieval + visual grounding vs OCR-then-text QA, with OCR-confidence guardrails.

## 3. Title, Questions, Objectives
**Title:** *Visual Document Question Answering with Layout-Aware Retrieval and Grounding.*
**RQs:** (1) Does region-level visual retrieval + VLM reading beat OCR-then-text QA on scans? (2) Does visual grounding reduce hallucination? (3) Does OCR-confidence gating catch unreliable regions?
**Objectives:** build vision doc-QA; scanned-doc benchmark; ablate region vs page, visual vs OCR-text.

## 4. Literature Review
**Known:** Donut removes OCR dependency and its error propagation (Kim et al., 2021); LayoutLM models text+layout for document understanding (Xu et al., 2019); CLIP-style joint embeddings enable visual retrieval (Radford et al., 2021). **Unexplored:** region-retrieval + visual-grounding + OCR-confidence evaluation for doc QA. **Contribution:** a grounded visual doc-QA reference.

## 5. Methodology
**Data:** scanned documents with QA pairs + gold page/region citations; noisy scans. **Analysis:** answer accuracy, grounding/hallucination rate, OCR-confidence correlation. **Evaluation:** region vs page retrieval; visual vs OCR-text.

## 6. Expected Outcomes
Region-level visual retrieval + grounding improves accuracy and reduces hallucination vs OCR-then-text; OCR-confidence gating flags unreliable regions.

## 7. Step-by-Step Implementation
1. Segment pages → regions; embed (+OCR). 2. Region retriever. 3. VLM answering + grounding. 4. OCR-confidence + PII + injection guards. 5. Benchmark + ablations.

## 8. Threats to Validity
Layout diversity; VLM cost; OCR quality; benchmark coverage.

## 9. References (verified)
1. Kim, G., et al. (2021). *OCR-free Document Understanding Transformer (Donut).* ECCV 2022. https://arxiv.org/abs/2111.15664
2. Xu, Y., et al. (2019). *LayoutLM: Pre-training of Text and Layout for Document Image Understanding.* KDD 2020. https://arxiv.org/abs/1912.13318
3. Radford, A., et al. (2021). *Learning Transferable Visual Models From Natural Language Supervision (CLIP).* ICML 2021. https://arxiv.org/abs/2103.00020

> Links fetched and confirmed during authoring; re-verify at submission.
