# Research Proposal — Form and Invoice Parser

> **Category:** Structured Output & Extraction · **Project #45** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Invoices, forms, and receipts encode data in spatial layout (key-value pairs, tables) that plain-text extraction destroys. Layout-aware pre-training (LayoutLM jointly models text + layout; Xu et al., 2019) and OCR-free document understanding (Donut; Kim et al., 2021) dramatically improve field extraction — critical for costly back-office automation.

## 2. Problem & Gap
**Problem:** errors in parsed financial documents are expensive; plain-text methods ignore layout and OCR noise. **Gap:** controlled comparison of layout-aware vs OCR-then-text extraction with confidence-based human-review routing and business-rule validation.

## 3. Title, Questions, Objectives
**Title:** *Layout-Aware Document Parsing with Confidence-Gated Human Review.*
**RQs:** (1) Does layout-aware (or OCR-free) extraction beat OCR-then-text on field accuracy? (2) Does confidence gating route the right fields to humans? (3) Do business-rule checks catch residual errors?
**Objectives:** build parser; invoice/form benchmark; ablate layout-aware vs text; confidence/rule guards.

## 4. Literature Review
**Known:** LayoutLM improves form/receipt understanding by modeling text+layout (Xu et al., 2019); Donut removes OCR dependency and its error propagation (Kim et al., 2021). **Unexplored:** confidence-gated review + business-rule validation study for document parsing. **Contribution:** a reliable document-parsing reference.

## 5. Methodology
**Data:** invoices/forms with gold fields + bounding boxes; noisy scans. **Analysis:** field accuracy, OCR-confidence correlation, review-routing precision, rule-catch rate. **Evaluation:** layout-aware vs OCR-text; OCR vs OCR-free.

## 6. Expected Outcomes
Layout-aware/OCR-free beats text extraction; confidence gating routes uncertain fields; business rules catch residual errors.

## 7. Step-by-Step Implementation
1. Preprocess + OCR/OCR-free. 2. Layout field model. 3. Confidence + business-rule validation. 4. Review routing + template retrieval. 5. Benchmark + ablations.

## 8. Threats to Validity
Layout diversity; OCR quality; template coverage; domain specificity.

## 9. References (verified)
1. Xu, Y., Li, M., Cui, L., Huang, S., Wei, F., & Zhou, M. (2019). *LayoutLM: Pre-training of Text and Layout for Document Image Understanding.* KDD 2020. https://arxiv.org/abs/1912.13318
2. Kim, G., Hong, T., Yim, M., Nam, J., Park, J., Yim, J., Hwang, W., Yun, S., Han, D., & Park, S. (2021). *OCR-free Document Understanding Transformer (Donut).* ECCV 2022. https://arxiv.org/abs/2111.15664

> Links fetched and confirmed during authoring; re-verify at submission.
