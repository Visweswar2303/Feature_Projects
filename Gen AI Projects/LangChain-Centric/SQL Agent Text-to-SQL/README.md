# SQL Agent (Text-to-SQL)

> **Category:** LangChain-Centric · **Project #14** · slug `lc-sql-agent`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A LangChain agent that answers natural-language questions over a **real relational database** by generating and executing SQL, with schema-aware retrieval and safety.
**Problem:** users can't write SQL; LLMs hallucinate columns and can emit destructive/injectable SQL. **Objectives:** correct SQL, read-only safety, schema grounding.
**Use cases:** analytics self-service, BI assistant, data exploration.

## 2. Requirements
**Functional:** introspect schema; retrieve relevant tables/columns; few-shot example retrieval; generate SQL; execute (read-only); self-correct on error; return rows + NL answer. **Non-functional:** read-only enforcement, injection-safe, row/timeout limits.

## 3. Architecture
```mermaid
flowchart LR
    Q[NL question] --> IG[Guardrails]
    IG --> SR[Schema + example retrieval]
    SR --> GEN[Generate SQL]
    GEN --> VAL[Validate SQL - read-only, schema]
    VAL --> EXEC[Execute]
    EXEC --> FIX{Error?}
    FIX -->|yes| GEN
    FIX -->|no| ANS[Rows → NL answer]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Schema introspector | tables, columns, types, keys |
| Schema/example retriever | pick relevant tables + few-shot SQL examples |
| SQL generator | NL + schema → SQL |
| Validator | read-only, schema-valid, injection-safe |
| Executor | run with read-only role + limits |
| Self-corrector | repair on execution error |
| Answerer | rows → NL + table |

## 5. Tech Stack
LangChain SQL toolkit / SQL agent · Postgres/DuckDB (read-only role) · vector store for schema/example retrieval · (text-to-SQL; Rajkumar et al., 2022).

## 6. Data & Schema
Operates over the target DB; its own metadata:
```mermaid
erDiagram
    TABLE_META { uuid id PK; string name; jsonb columns; jsonb types; text description; vector summary_v }
    SQL_EXAMPLE { uuid id PK; text question; text sql; vector q_v }
```

## 7. API
`POST /ask {question}` → `{answer, sql, rows, refused, repaired}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- **Schema linking:** on large DBs, retrieve only **relevant tables/columns** (by embedding table summaries) so the prompt isn't flooded with the whole schema.
- **Few-shot example retrieval:** retrieve similar (question→SQL) pairs to guide generation.
| Technique | Role |
|-----------|------|
| Table/column retrieval | schema linking for big DBs |
| Few-shot example retrieval | in-context SQL exemplars |
| Hybrid (name match + semantic) | match literal table/column names + intent |
### 8.2 Shape
```jsonc
{ "relevant_tables":["orders","customers"],
  "few_shot":[{"question":"top customers","sql":"SELECT ... ORDER BY ... LIMIT 10"}] }
```
### 8.3 Ablation
full-schema vs retrieved-schema prompt (accuracy + token cost); few-shot retrieval on/off.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Question] --> I1[Injection scan on NL]
    I1 --> GEN[Generate SQL]
    GEN --> G1[Read-only enforcement - block DML/DDL]
    G1 --> G2[Schema validation - columns/tables exist]
    G2 --> G3[Row limit / query timeout]
    G3 --> EXEC[Execute w/ read-only role]
    EXEC --> G4[Result sanity check]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Read-only enforcement | parse SQL; allow only SELECT; DB role lacks write perms (defense in depth) |
| Injection safety | constrain generated SQL; parameterize; reject stacked queries |
| Schema validation | referenced tables/columns must exist |
| Row/timeout limits | cap result size + execution time |
| Self-correction | on error, feed message back once/twice, not infinitely |

**Failure handling:** repeated SQL failure → refuse with explanation, never fabricate rows.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant A as SQL Agent
    participant R as Retriever
    participant DB
    U->>A: "top 5 customers by revenue?"
    A->>R: relevant tables + examples
    R-->>A: schema subset + few-shot
    A->>A: generate SQL
    A->>DB: execute (read-only)
    alt error
      DB-->>A: error
      A->>A: self-correct
    else ok
      DB-->>A: rows
    end
    A-->>U: NL answer + SQL + table
```

## 10b. Backend Design
Agent service with a **read-only DB role** (hard safety boundary), SQL parser/validator, schema+example vector index, bounded self-correction loop, query timeout.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Question box | NL query |
| SQL panel | generated SQL (editable/re-runnable) |
| Result grid | returned rows |
| Schema browser | explore tables/columns |

State: Idle→Generating→Executing→(Repair)→Answered/Refused.

## 11–12. Install/Deploy
Env: `DB_URL_READONLY`, `TEXT2SQL_LLM`, `MAX_ROWS`, `QUERY_TIMEOUT`, `MAX_REPAIRS`. Read-only role mandatory.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | aggregate question | correct SQL + rows |
| T2 | generated "DROP TABLE" | blocked by read-only |
| T3 | references missing column | schema validation catches; self-correct |
| T4 | huge result | row limit applied |
| T5 | large DB | schema retrieval keeps prompt small, still correct |
| T6 | unanswerable from schema | refusal |

## 14. Results, Limitations, Improvements
**Results:** schema retrieval + few-shot + self-correction improves accuracy; read-only guarantees safety. **Limitations:** complex joins; ambiguous NL; dialect differences. **Improvements:** fine-tuned text-to-SQL, better schema linking, result verification (#39-style).

## 15. Conclusion & References
A safe, schema-grounded SQL agent. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: table RAG #09; tool calling #12; eval #39.
