# Research Proposal — Knowledge Graph RAG

> **Category:** RAG & Knowledge Systems · **Project #05** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Flat-chunk RAG retrieves isolated passages and struggles with **multi-hop** and **global/whole-corpus** questions. Graph-based RAG indexes entities and relations and builds hierarchical community summaries, enabling query-focused summarization over an entire corpus (Edge et al., 2024). This matters for investigative, compliance, and sensemaking tasks where relationships, not single passages, carry the answer.

## 2. Problem & Gap
**Problem:** standard RAG cannot connect facts across documents or synthesize corpus-wide themes, and offers no relation-level faithfulness guarantee. **Gap:** controlled comparison of graph vs vector vs hybrid retrieval on multi-hop/global questions, with an explicit relation-hallucination guardrail and entity-level access control — rarely evaluated together.

## 3. Title, Questions, Objectives
**Title:** *Graph-Augmented RAG for Multi-Hop and Global Question Answering with Relation-Faithfulness Guarantees.*
**RQs:** (1) Does graph/hybrid retrieval beat flat RAG on multi-hop and global questions? (2) Can a relation-hallucination guardrail ensure asserted relations exist as evidenced edges? (3) Does entity-level ACL prevent leakage without hurting accuracy?
**Objectives:** build extraction→graph→community pipeline; multi-hop + global eval sets; ablate retrieval modes; test faithfulness + ACL.

## 4. Literature Review
**Known:** GraphRAG constructs an entity knowledge graph + community summaries for query-focused global summarization, outperforming naive RAG on sensemaking (Edge et al., 2024); RAG grounds generation in retrieved evidence (Lewis et al., 2020). **Unexplored:** joint evaluation of multi-hop/global accuracy + relation faithfulness + entity ACL. **Contribution:** a graph-RAG reference with enforced relation faithfulness and access control.

## 5. Methodology
**Data:** corpus with multi-hop QA pairs + global/thematic questions + gold entities/relations; access-labelled entities. **Analysis:** multi-hop accuracy, global-answer quality, relation-faithfulness rate, ACL-leak rate, extraction quality (precision/recall of triples). **Evaluation:** ablate graph/vector/hybrid; k-hop depth; community level.

## 6. Expected Outcomes
Graph/hybrid improves multi-hop + global answering; relation guardrail yields high relation faithfulness; entity ACL yields near-zero leakage.

## 7. Step-by-Step Implementation
1. Entity/relation extraction with provenance. 2. Graph store + community detection + summaries. 3. Entity linking + k-hop retrieval. 4. Hybrid fuse with vector passages. 5. Relation-hallucination + ACL guardrails. 6. Multi-hop/global eval sets + metrics. 7. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Extraction errors propagate; graph-build cost limits scale; community-detection sensitivity; judge bias on global answers.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Edge, D., Trinh, H., Cheng, N., Bradley, J., Chao, A., Mody, A., Truitt, S., Metropolitansky, D., Ness, R. O., & Larson, J. (2024). *From Local to Global: A Graph RAG Approach to Query-Focused Summarization.* https://arxiv.org/abs/2404.16130

> Links fetched and confirmed during authoring; re-verify at submission.
