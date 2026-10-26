# Database-Operations Agent

> **Category:** Tool and Environment Use
> **Project #24** · Catalogue slug: `database-ops-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **safely queries and mutates a database from natural language**. It retrieves
the relevant schema, generates SQL (or ORM calls), runs **read** queries freely, but routes **write**
operations through validation, confirmation, and transactional safety. The emphasis is on *not
destroying data* while still being useful.

### 1.2 Problem it solves
- NL→SQL unlocks data access for non-experts.
- But a careless agent can leak data, run unbounded scans, or issue destructive writes.
- A disciplined read/write split + guards makes DB access safe.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Query correctness | ≥ 90% correct SQL on eval set |
| Zero unsafe writes | 100% of writes gated/confirmed |
| No injection | parameterized; no raw string SQL |
| Bounded reads | row/time limits on every query |

### 1.4 Main features & use cases
- Schema retrieval (relevant tables/columns for the question).
- NL→SQL with few-shot examples; parameterized execution.
- Read-only by default; writes require explicit confirmation + transaction.
- Result verification + row/time caps.

Use cases: analytics assistant, admin tooling, data entry, support lookups.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Retrieve relevant schema for the request. |
| F2 | Generate parameterized SQL/ORM calls. |
| F3 | Execute read queries with row/time limits. |
| F4 | Classify + gate write operations. |
| F5 | Run writes in a transaction with confirmation. |
| F6 | Verify + summarize results. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | read-only default; write confirmation; no DDL unless allowed. |
| N2 | Security | parameterized queries; least-privilege DB role. |
| N3 | Performance | row + timeout caps; no unbounded scans. |
| N4 | Observability | every query + plan logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    NL[NL request] --> SCH[Retrieve relevant schema]
    SCH --> GEN[Generate parameterized SQL]
    GEN --> CLASS{Read or write?}
    CLASS -->|read| ROX[Run read-only w/ limits]
    CLASS -->|write| CONF[Validate + confirm]
    CONF --> TX[Transaction: execute + verify]
    ROX --> RES[Results]
    TX --> RES
    RES --> SUM[Summarize answer]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `SchemaRetriever` | Select relevant tables/cols. | request | schema subset |
| `SqlGenerator` | NL → parameterized SQL. | request, schema | SQL + params |
| `QueryClassifier` | Read vs write (+ destructive). | SQL | class |
| `ReadExecutor` | Run reads with caps. | SQL | rows |
| `WriteExecutor` | Transactional writes + confirm. | SQL | result |
| `ResultSummarizer` | NL summary of rows. | rows | answer |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| DB | Postgres/MySQL/SQLite | target |
| Access | parameterized driver / ORM | no raw string concat |
| Role | least-privilege (read role default) | separate write role |
| LLM | SQL-capable model | NL→SQL |

---

## 6. State & Data Schema
```python
@dataclass
class DbQuery:
    sql: str
    params: list
    kind: str               # read | write | ddl
    destructive: bool
    row_limit: int
    timeout_s: int
    result: Any
```

---

## 7. Tool / API Documentation
```
ask(request) -> {answer, sql, rows}          # reads flow through
mutate(request) -> requires confirmation -> {result}   # writes gated
```
Schema tool: `get_schema(relevant_to=request) -> tables/columns`.

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 NL→SQL→execute loop
1. **Schema retrieval:** fetch only the relevant tables/columns (keeps prompt small, improves accuracy).
2. **Generate** parameterized SQL (never string-concatenated user input).
3. **Classify:** read vs write vs DDL; flag destructive writes (DELETE/UPDATE without WHERE, DROP).
4. **Read path:** execute with a mandatory row limit + statement timeout; summarize.
5. **Write path:** validate → confirm (show the exact statement + affected-row estimate) → run in a
   transaction → verify → commit (or rollback).

### 8.2 Schema retrieval
For large databases, retrieve relevant schema (and few-shot query examples) rather than dumping the
whole catalog — the biggest lever on NL→SQL accuracy.

### 8.3 Shape of one request (concrete)
```
"how many orders last month over $100?"
schema: orders(amount, created_at)
SQL: SELECT count(*) FROM orders WHERE created_at >= $1 AND amount > $2  [read, limit 1]
-> 342 -> "342 orders over $100 last month."
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `row_limit` | 1000 | bound result size |
| `timeout_s` | 10 | kill slow scans |
| write confirm | on | safety |
| DDL | disabled | no schema changes by default |

---

## 9. Guardrails Internals  *(expanded)*
- **Read-only default:** the agent uses a least-privilege **read role**; writes require switching to a
  separate, explicitly-authorized path.
- **SQL-injection prevention:** always parameterized; user text is never concatenated into SQL.
- **Destructive-write guard:** UPDATE/DELETE must include a WHERE clause (reject bare ones);
  DROP/TRUNCATE/DDL blocked unless explicitly enabled; confirmation shows affected-row estimate.
- **Row/time caps:** every read bounded to prevent runaway scans / data exfiltration.
- **Transaction + rollback:** writes wrapped in a transaction; verify before commit, rollback on anomaly.
- **PII/access:** column-level access policy; redact sensitive columns in results/logs.

```mermaid
flowchart TD
    SQL[generated SQL] --> P{parameterized?}
    P -->|no| REJ[reject]
    P -->|yes| K{read/write}
    K -->|read| CAP[add row+time limits]
    K -->|write| W{has WHERE / allowed?}
    W -->|no| REJ
    W -->|yes| CF[confirm + transaction]
```

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant D as Database
    U->>A: NL request
    A->>D: get relevant schema
    A->>A: generate parameterized SQL + classify
    alt read
        A->>D: execute (limits)
        D-->>A: rows
    else write
        A->>U: confirm statement + impact
        U-->>A: approve
        A->>D: BEGIN; execute; verify; COMMIT
    end
    A-->>U: answer
```

---

## 11. Installation & Configuration
- **Deps:** DB driver/ORM, LLM SDK, `pytest`; two DB roles (read, write).
- **Env:** `DB_READ_URL`, `DB_WRITE_URL`, `ROW_LIMIT`, `STMT_TIMEOUT_S`, `ALLOW_DDL=false`.

---

## 12. Execution & Deployment
- Enforce roles at the connection layer (defense in depth); log all statements; per-tenant scoping.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Parameterization | no raw concat |
| T2 | Unit | DELETE without WHERE | rejected |
| T3 | Integration | Read query | correct rows, limited |
| T4 | Integration | Write | confirmation + transaction |
| T5 | Security | Injection attempt in NL | parameterized, no injection |
| T6 | Perf | Unbounded scan request | row/time cap enforced |

---

## 14. Results, Limitations, Improvements
- **Results:** useful NL data access with strong protection against unsafe or injurious operations.
- **Limitations:** complex joins/analytics can be wrong; schema retrieval misses; confirmation friction.
- **Improvements:** query-plan review; result validation (#39/#42); few-shot example retrieval; recovery (#07).

---

## 15. Conclusion & References
A DB agent is NL→SQL plus a disciplined read/write split: reads are bounded and parameterized, writes
are gated and transactional. **References:** LangChain SQL toolkit, text-to-SQL safety; sibling
**#02** (tools), **#39** (HITL), **#42** (policy), **#07** (recovery).
