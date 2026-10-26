# Research Proposal — HyDE and Query-Transform RAG

> **Category:** RAG & Knowledge Systems · **Project #08** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
The raw user query is frequently a poor retrieval key. Query-transformation methods rewrite or expand it before retrieval: HyDE embeds a *hypothetical answer* to bridge the question–answer embedding gap (Gao et al., 2022); step-back prompting evokes higher-level reasoning via abstraction (Zheng et al., 2023); multi-query and decomposition broaden coverage and handle multi-hop. These can substantially change recall — but each adds cost and risk.

## 2. Problem & Gap
**Problem:** practitioners pick a transform by folklore, not evidence; there's no controlled, query-typed comparison with cost accounting on one corpus. **Gap:** a head-to-head study of HyDE vs multi-query vs step-back vs decomposition across query *types*, measuring recall, answer faithfulness, latency, and tokens — plus a safety analysis of HyDE's fabricated-document leakage risk.

## 3. Title, Questions, Objectives
**Title:** *When Does Query Transformation Help? A Controlled Study of HyDE, Multi-Query, Step-Back, and Decomposition for RAG.*
**RQs:** (1) Which transform maximizes recall/faithfulness for which query type? (2) What is each transform's latency/token cost? (3) Does an explicit grounding guardrail prevent HyDE's hypothetical document from contaminating answers?
**Objectives:** build the transform bench; query-typed eval set; per-transform metrics + cost; leakage test.

## 4. Literature Review
**Known:** HyDE enables zero-shot dense retrieval without relevance labels by embedding a generated hypothetical document (Gao et al., 2022); step-back abstraction improves reasoning-heavy retrieval/QA (Zheng et al., 2023); RAG grounds generation (Lewis et al., 2020). **Unexplored:** unified query-typed comparison with cost and a HyDE-leakage safety evaluation. **Contribution:** an evidence-based transform-selection decision table + reusable transform layer.

## 5. Methodology
**Data:** corpus with labelled relevance; queries tagged factoid / paraphrase-hard / multi-hop / reasoning. **Analysis:** recall@k, nDCG, faithfulness, latency, tokens per transform; HyDE-leakage rate. **Evaluation:** per-type A/B across transforms; report decision table.

## 6. Expected Outcomes
HyDE helps vocabulary-mismatch; multi-query helps under-specified; step-back helps reasoning; decomposition helps multi-hop; all cost more than passthrough. Grounding guardrail keeps HyDE leakage ≈ 0.

## 7. Step-by-Step Implementation
1. Transform layer (HyDE/multi-query/step-back/decompose). 2. Wire to hybrid retriever (#02). 3. Aggregation (RRF + dedup). 4. Grounding guardrail forbidding hypothetical-doc citation. 5. Query-typed eval set + metrics. 6. Run compare; build decision table.

## 8. Threats to Validity
Query-type labelling subjectivity; transform-prompt sensitivity; corpus specificity; judge bias in faithfulness.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Gao, L., Ma, X., Lin, J., & Callan, J. (2022). *Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE).* https://arxiv.org/abs/2212.10496
3. Zheng, H. S., Mishra, S., Chen, X., Cheng, H.-T., Chi, E. H., Le, Q. V., & Zhou, D. (2023). *Take a Step Back: Evoking Reasoning via Abstraction in Large Language Models.* https://arxiv.org/abs/2310.06117

> Links fetched and confirmed during authoring; re-verify at submission.
