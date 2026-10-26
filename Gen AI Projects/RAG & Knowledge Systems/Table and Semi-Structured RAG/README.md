# Table and Semi-Structured RAG

> **Category:** RAG & Knowledge Systems · **Project #09** · slug `table-rag`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** RAG that retrieves over and reasons about **tables, CSVs, and spreadsheets** — answering numeric/aggregate questions ("total revenue in Q3?", "which region grew fastest?") that flat-text RAG gets wrong.
**Problem:** tables lose meaning when linearized into text chunks; numeric reasoning hallucinates. **Objectives:** accurate table retrieval, correct numeric answers via computation (not guessing), type/unit validation.
**Use cases:** financial reports, analytics Q&A, catalog/data-sheet queries.

## 2. Requirements
**Functional:** ingest tables + surrounding text; table-aware chunking + summaries; retrieve relevant tables; route numeric queries to **text-to-SQL / computation** rather than free-text generation; validate types/units. **Non-functional:** numeric correctness; traceable computation; schema-aware.

## 3. Architecture
```mermaid
flowchart TB
    subgraph Index
        SRC[Tables + docs] --> TP[Table parser]
        TP --> TSUM[Table summaries → embed]
        TP --> DB[(Relational store of tables)]
        TSUM --> VDB[(Vector store)]
    end
    subgraph Query
        Q[Question] --> IG[Guardrails]
        IG --> RT[Retrieve relevant table via summary]
        RT --> VDB
        RT --> ROUTE{Numeric/aggregate?}
        ROUTE -->|yes| SQL[Text-to-SQL → execute on DB]
        ROUTE -->|no| TXT[Text answer from table context]
        SQL --> OG[Guardrails: numeric/type]
        TXT --> OG
    end
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Table parser | extract tables, headers, types; keep caption/context |
| Table summarizer | NL summary of each table for retrieval |
| Relational store | load tables as queryable SQL tables |
| Retriever | find relevant table(s) via summary embeddings |
| Query router | numeric → SQL path; descriptive → text path |
| Text-to-SQL | generate + execute SQL (Zhong et al., 2017 line) |
| Validator | type/unit/range checks on results |

## 5. Tech Stack
Table extraction (camelot/tabula/LLM) · SQL engine (DuckDB/Postgres) · vector store for table summaries · text-to-SQL · validation.

## 6. Data & Schema
```mermaid
erDiagram
    TABLE_DOC ||--o{ TABLE_META : has
    TABLE_META ||--|| TABLE_SUMMARY : has
    TABLE_SUMMARY ||--|| EMBEDDING : has
    TABLE_DOC { uuid id PK; string source; string title }
    TABLE_META { uuid id PK; uuid doc_id FK; string sql_table_name; jsonb columns; jsonb dtypes; text caption }
    TABLE_SUMMARY { uuid table_id PK; text summary }
    EMBEDDING { uuid table_id PK; vector v }
```
Actual table rows live in the relational store as real SQL tables (name in `TABLE_META.sql_table_name`).

## 7. API
`POST /ask {question}` → `{answer, mode:"sql"|"text", sql?, result_table?, citations, refused}`

## 8. Retrieval Internals  ⭐
### 8.1 Retrieval data
- **Two layers:** (1) a **table-summary index** (dense) to *find the right table*; (2) the **relational store** holding the actual rows to *compute the answer*.
- Table summary includes title, caption, column names + types, and a few sample rows — this is what gets embedded.
### 8.2 Techniques
| Technique | Role |
|-----------|------|
| Summary-index retrieval | match question → relevant table(s) semantically |
| Column/metadata retrieval | identify relevant columns for the query |
| Text-to-SQL | translate NL → executable SQL over the found table |
| Hybrid (text fallback) | descriptive questions use passage context |
### 8.3 Numeric-query flow (key design)
```mermaid
flowchart TD
    Q[Numeric question] --> R[Retrieve table via summary]
    R --> S[Generate SQL against that table's schema]
    S --> X[Execute SQL on relational store]
    X --> V[Validate type/unit/range]
    V --> A[Answer with the computed value + SQL shown]
```
**Insight:** never let the LLM *guess* a sum — retrieve the table, generate SQL, and **execute** it. The number comes from the database, not the model.
### 8.4 Shape of retrieved record
```jsonc
{ "table_id":"t_4","sql_table_name":"q3_revenue","columns":["region","revenue"],
  "dtypes":{"revenue":"numeric"},"summary":"Q3 revenue by region","score":0.88 }
```
### 8.5 Ablation
summary-index vs raw-text chunking of tables; SQL-execution path vs free-text numeric answer (accuracy gap); column-retrieval on/off.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> I1[SQL-injection-safe generation - parameterized/whitelisted]
    I1 --> I2[Read-only execution]
    I2 --> PIPE[Retrieve + SQL + Execute]
    PIPE --> O1[Numeric hallucination check - value came from execution, not LLM]
    O1 --> O2[Type/unit/range validation]
    O2 --> O3[Grounding: cite table + SQL]
    O3 --> O4[Refusal gate]
```
| Guardrail | Mechanism |
|-----------|-----------|
| **Numeric hallucination** | numeric answers MUST originate from executed SQL, not generated text |
| Type/unit/range validation | result dtype matches column; units consistent; sanity ranges |
| Read-only SQL | generated SQL runs with read-only role; DDL/DML blocked |
| SQL-injection safety | constrain to SELECT over the retrieved table; validate against schema |
| Grounding | show the SQL + source table as citation |

**Failure handling:** SQL error → repair once with schema hint; invalid result → refuse rather than fabricate a number.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant API
    participant R as Retriever
    participant SQL as Text-to-SQL
    participant DB
    U->>API: /ask("total Q3 revenue?")
    API->>R: find table (summary index)
    R-->>API: q3_revenue schema
    API->>SQL: generate SELECT SUM(revenue)...
    SQL->>DB: execute (read-only)
    DB-->>API: computed value
    API->>API: validate type/unit
    API-->>U: answer + SQL + table citation
```

## 10b. Backend Design
Ingest loads tables into a relational store (DuckDB/Postgres) + builds summary index. Ask Service routes numeric↔text, runs SQL with a read-only role, validates. SQL execution sandboxed and time-bounded.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Question box | NL query |
| Answer + "show SQL" | value plus the SQL that produced it (trust) |
| Result table viewer | render returned rows |
| Table catalog | browse available tables + summaries |

Frontend↔backend: `/ask`; render `mode`, `sql`, `result_table`. State: Idle→Retrieving→Computing→Answered/Refused.

## 11–12. Install/Deploy
Env: `SQL_ENGINE_URL` (read-only role), `TEXT2SQL_LLM`, `EMBEDDING_MODEL`. Ingest loads tables; Ask Service replicas; sandboxed SQL.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | "total Q3 revenue" | correct SUM via executed SQL |
| T2 | "which region grew fastest" | correct via SQL, not guess |
| T3 | LLM free-text numeric vs SQL path | SQL path correct; free-text often wrong |
| T4 | generated SQL tries DELETE | blocked (read-only) |
| T5 | result unit mismatch | validation flags |
| T6 | table not found | refusal |

## 14. Results, Limitations, Improvements
**Results:** SQL-execution path dramatically beats free-text numeric answers. **Limitations:** text-to-SQL errors on complex joins; messy table extraction; schema ambiguity. **Improvements:** schema-linking retrieval, few-shot SQL example retrieval (see #14 SQL Agent), fine-tuned text-to-SQL, self-correction (#29).

## 15. Conclusion & References
Table RAG that **computes** numeric answers via executed SQL with validation guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: text-to-SQL depth #14; retrieval #02; self-correction #29.
