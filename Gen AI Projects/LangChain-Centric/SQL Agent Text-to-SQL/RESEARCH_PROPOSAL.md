# Research Proposal — SQL Agent (Text-to-SQL)

> **Category:** LangChain-Centric · **Project #14** · Companion to `README.md`. Citations verified.

## 1. Topic & Why It Matters
Natural-language database access democratizes analytics but requires correct, safe SQL generation. LLMs are capable text-to-SQL generators (Rajkumar et al., 2022), yet they hallucinate schema elements and can emit destructive or injectable SQL. Schema linking (retrieving relevant tables) and read-only safety are central research/engineering levers.

## 2. Problem & Gap
**Problem:** SQL hallucination on large schemas, plus safety risks (DML/DDL, injection). **Gap:** combined study of schema-retrieval + few-shot-retrieval + self-correction for accuracy *and* read-only/injection guardrails, measured together.

## 3. Title, Questions, Objectives
**Title:** *Schema-Grounded, Read-Only Text-to-SQL Agents: Retrieval and Self-Correction with Safety Guarantees.*
**RQs:** (1) Does retrieving relevant tables/columns improve SQL accuracy and cut tokens on large schemas? (2) Does few-shot example retrieval + self-correction improve executability/accuracy? (3) Do read-only + schema-validation guardrails prevent unsafe/invalid SQL without hurting success?
**Objectives:** build agent; NL→SQL benchmark over a real DB; ablate retrieval/self-correction; test safety.

## 4. Literature Review
**Known:** LLMs show strong zero/few-shot text-to-SQL ability, sensitive to prompt/schema representation (Rajkumar et al., 2022); earlier work framed NL→SQL as learnable generation (Seq2SQL; Zhong et al., 2017). **Unexplored:** joint accuracy+safety evaluation with schema/example retrieval and self-correction. **Contribution:** a safe, schema-grounded SQL-agent reference.

## 5. Methodology
**Data:** a database + NL questions with gold SQL/answers (lookup/aggregate/join); adversarial prompts seeking writes. **Analysis:** execution accuracy, SQL validity, token cost, unsafe-SQL block-rate. **Evaluation:** ablate full vs retrieved schema, few-shot on/off, self-correct on/off.

## 6. Expected Outcomes
Schema retrieval improves accuracy + cuts tokens; few-shot + self-correction raise executability; read-only + validation block unsafe SQL.

## 7. Step-by-Step Implementation
1. Schema introspection + summary/example index. 2. SQL generation with retrieved context. 3. Validator (read-only, schema, injection) + read-only role. 4. Bounded self-correction. 5. Benchmark + ablations. 6. Measure vs RQ1–RQ3.

## 8. Threats to Validity
Schema/dialect specificity; benchmark coverage; model-version effects; NL ambiguity.

## 9. References (verified)
1. Zhong, V., Xiong, C., & Socher, R. (2017). *Seq2SQL: Generating Structured Queries from Natural Language using Reinforcement Learning.* https://arxiv.org/abs/1709.00103
2. Rajkumar, N., Li, R., & Bahdanau, D. (2022). *Evaluating the Text-to-SQL Capabilities of Large Language Models.* https://arxiv.org/abs/2204.00498

> Links fetched and confirmed during authoring; re-verify at submission.
