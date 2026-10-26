# Research Proposal — Code RAG Repo Assistant

> **Category:** RAG & Knowledge Systems · **Project #07** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Retrieval over source code differs from prose: code has structure (symbols, scopes, call graphs), exact-identifier matching matters, and chunking must respect function/class boundaries. Code-specialized foundation models (Rozière et al., 2023) and fine-grained late-interaction retrieval (Khattab & Zaharia, 2020) offer levers unavailable to generic text RAG. This matters for developer productivity and safe code understanding.

## 2. Problem & Gap
**Problem:** generic text-chunk RAG fragments code and retrieves imprecisely; it can also surface secrets. **Gap:** controlled comparison of AST-aware symbol chunking + hybrid/symbol retrieval vs naive text chunking for code QA, with citation-precision and secret-leakage evaluation.

## 3. Title, Questions, Objectives
**Title:** *Symbol-Aware Retrieval for Code Question Answering: AST Chunking, Hybrid Retrieval, and Secret-Safe Generation.*
**RQs:** (1) Does AST-aware symbol chunking improve code retrieval + citation precision over naive chunking? (2) Does adding a symbol/call-graph index improve structural queries ("who calls X")? (3) Can a secret-redaction guardrail prevent credential leakage from retrieved code?
**Objectives:** build symbol-aware index; code QA eval set; ablate chunking + symbol lookup; test secret redaction.

## 4. Literature Review
**Known:** code LLMs (Code Llama) provide strong code understanding/generation (Rozière et al., 2023); ColBERT's late interaction gives fine-grained, efficient matching useful for identifier-level similarity (Khattab & Zaharia, 2020); RAG grounds generation (Lewis et al., 2020). **Unexplored:** joint evaluation of AST chunking + symbol retrieval + secret guardrails for repo QA. **Contribution:** a symbol-aware Code RAG reference with citation-precision and secret-safety metrics.

## 5. Methodology
**Data:** repositories with QA pairs (definition, usage, explanation) + gold `path:line`; planted-secret test set. **Analysis:** citation precision/recall, structural-query accuracy, answer faithfulness, secret-leak rate. **Evaluation:** ablate AST vs naive chunking; +/- symbol graph; bi-encoder vs ColBERT.

## 6. Expected Outcomes
AST chunking + symbol graph improves precision on code queries; ColBERT helps identifier-level matching; secret guardrail reaches near-zero leakage.

## 7. Step-by-Step Implementation
1. AST parser → symbol-aware chunks. 2. Dense + lexical + symbol-graph indexes. 3. Retrieval routing by intent. 4. Code-aware generation with `path:line` citations. 5. Secret + license guardrails. 6. Code QA eval set + metrics. 7. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Parser language coverage; repo specificity; secret-scan false negatives; citation staleness across commits.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Rozière, B., et al. (2023). *Code Llama: Open Foundation Models for Code.* https://arxiv.org/abs/2308.12950
3. Khattab, O., & Zaharia, M. (2020). *ColBERT: Efficient and Effective Passage Search via Contextualized Late Interaction over BERT.* SIGIR 2020. https://arxiv.org/abs/2004.12832

> Links fetched and confirmed during authoring; re-verify at submission.
