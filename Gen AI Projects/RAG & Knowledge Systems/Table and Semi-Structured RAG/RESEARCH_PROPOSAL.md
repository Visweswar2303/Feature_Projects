# Research Proposal — Table and Semi-Structured RAG

> **Category:** RAG & Knowledge Systems · **Project #09** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Much enterprise knowledge is tabular. Linearizing tables into text destroys structure and invites numeric hallucination, because LLMs approximate arithmetic rather than compute it. Translating natural language to executable queries (text-to-SQL; Zhong et al., 2017) lets the **database** produce the number while the LLM handles language — a reliability lever flat RAG lacks.

## 2. Problem & Gap
**Problem:** flat-text RAG mis-answers aggregate/numeric questions over tables. **Gap:** limited controlled comparison of a retrieve-then-execute-SQL pipeline (with numeric/type guardrails) against free-text numeric generation on table QA, including the retrieval step of *finding the right table*.

## 3. Title, Questions, Objectives
**Title:** *Compute, Don't Guess: Retrieval-and-Execute Table QA with Numeric Guardrails.*
**RQs:** (1) Does routing numeric questions to executed SQL beat free-text generation on accuracy? (2) Does summary-index table retrieval reliably select the correct table? (3) Do numeric/type/range guardrails catch remaining errors?
**Objectives:** build retrieve→SQL→execute→validate pipeline; table QA eval set; ablate SQL vs free-text and retrieval strategy.

## 4. Literature Review
**Known:** NL→SQL generation is a long-standing task (Seq2SQL; Zhong et al., 2017); RAG grounds generation in retrieved content (Lewis et al., 2020). **Unexplored:** combined *table-retrieval + execute-SQL + numeric guardrail* evaluation for enterprise table QA. **Contribution:** a reliable table-QA reference where numbers come from execution, with validation.

## 5. Methodology
**Data:** tables + NL questions (lookup, aggregate, comparison) with gold answers + gold SQL. **Analysis:** numeric accuracy, table-selection accuracy, SQL executability, guardrail catch-rate. **Evaluation:** ablate SQL-path vs free-text; summary-index vs text-chunk retrieval.

## 6. Expected Outcomes
SQL-execution path yields far higher numeric accuracy; summary-index selects correct tables; guardrails catch type/unit/range errors.

## 7. Step-by-Step Implementation
1. Table parser → relational store + summaries. 2. Summary-index retrieval. 3. Numeric/text router. 4. Text-to-SQL + read-only execution. 5. Numeric/type/range + injection guardrails. 6. Table QA eval set + metrics. 7. Ablate vs RQ1–RQ3.

## 8. Threats to Validity
Table-extraction quality; text-to-SQL failures on complex schemas; benchmark representativeness; schema ambiguity.

## 9. References (verified)
1. Lewis, P., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* NeurIPS 2020. https://arxiv.org/abs/2005.11401
2. Zhong, V., Xiong, C., & Socher, R. (2017). *Seq2SQL: Generating Structured Queries from Natural Language using Reinforcement Learning.* https://arxiv.org/abs/1709.00103

> Links fetched and confirmed during authoring; re-verify at submission.
