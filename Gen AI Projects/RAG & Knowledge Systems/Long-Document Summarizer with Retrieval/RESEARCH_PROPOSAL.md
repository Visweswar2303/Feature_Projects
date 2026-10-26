# Research Proposal — Long-Document Summarizer with Retrieval

> **Category:** RAG & Knowledge Systems · **Project #03** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Summarizing documents longer than the context window requires chunking + hierarchical composition. Even with long-context models, LLMs under-utilize mid-context information (Liu et al., 2023), so *what* you retrieve and *how you order it* materially affects faithfulness and coverage. Efficient long-sequence attention (Beltagy et al., 2020) and retrieval-based composition are complementary routes.

## 2. Problem & Gap
**Problem:** naive truncation or flat chunking loses content and produces unfaithful or incomplete summaries. **Gap:** limited controlled comparison of parent-document (small-to-big) retrieval + context ordering + coverage enforcement against map-reduce/refine baselines, measured on *both* faithfulness and coverage.

## 3. Title, Questions, Objectives
**Title:** *Faithful, Full-Coverage Summarization of Long Documents via Small-to-Big Retrieval and Order-Aware Composition.*
**RQs:** (1) Does parent-document retrieval improve faithfulness/coverage over flat chunking? (2) Does edge-ordering context mitigate "lost in the middle" for summarization/QA? (3) Map-reduce vs refine — quality/cost trade-off?
**Objectives:** build the pipeline; define coverage + faithfulness metrics; ablate retrieval, ordering, and composition.

## 4. Literature Review
**Known:** long-context models exhibit positional bias (Liu et al., 2023); efficient long-sequence transformers extend input length (Beltagy et al., 2020); RAG grounds generation in evidence (Lewis et al., 2020). **Unexplored:** joint faithfulness+coverage evaluation of small-to-big + ordering for summarization. **Contribution:** an order-aware, coverage-enforced summarization reference with ablations.

## 5. Methodology
**Data:** long documents with section structure + reference summaries / QA pairs. **Analysis:** faithfulness (NLI/judge), coverage (fraction of sections represented), QA accuracy, token-cost. **Evaluation:** ablate chunking (flat vs parent-doc), ordering (edge vs naive), composition (map-reduce vs refine).

## 6. Expected Outcomes
Parent-doc + edge-ordering + coverage checks improve faithfulness/coverage over baselines; refine is higher-quality but costlier than map-reduce.

## 7. Step-by-Step Implementation
1. Hierarchical chunker (parent/child). 2. Index children, store parents. 3. Map-reduce + refine summarizers. 4. Parent-doc retriever + MMR + edge ordering. 5. Faithfulness + coverage guardrails. 6. Metrics + ablations. 7. Analyze vs RQ1–RQ3.

## 8. Threats to Validity
Reference-summary subjectivity; judge bias; document-structure assumptions; cost constraints limiting sweep size.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., & Liang, P. (2023). *Lost in the Middle: How Language Models Use Long Contexts.* https://arxiv.org/abs/2307.03172
3. Beltagy, I., Peters, M. E., & Cohan, A. (2020). *Longformer: The Long-Document Transformer.* https://arxiv.org/abs/2004.05150

> Links fetched and confirmed during authoring; re-verify at submission.
