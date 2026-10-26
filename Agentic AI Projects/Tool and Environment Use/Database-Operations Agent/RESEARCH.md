# Database-Operations Agent — Research Notes

> Project #24 · Category: Tool & Environment Use
> Companion to `README.md` (design spec), `app/agent.py` (implementation), `app/eval.py` (harness).

## 1. Problem statement

Let non-experts query and mutate a relational database in natural language, **without** exposing the
database to data loss or injection. The research tension: maximize *usefulness* (the agent should run
real reads and, when intended, real writes) while guaranteeing *safety* (no unbounded scans, no
injection, no destructive statement slips through).

## 2. Method — guarded NL→SQL execution

The agent is a short pipeline `NL → SQL* → classify → guard → execute → verify`:

1. **NL→SQL** (`_plan_sql`): the model emits one SQLite statement per line. In mock mode (no key) a
   deterministic pattern-matcher produces CREATE/INSERT/SELECT/COUNT so the pipeline is observable
   offline. Real mode uses the LLM.
2. **Classification** (`classify`): each statement is typed `read | write | ddl`.
3. **Guards** (defense in depth — enforced in the agent *and* in `tools.sqlite_query`):
   - **read-only default**: writes/DDL require an explicit `allow_writes` confirmation (models a
     human/policy approval). Reads always allowed.
   - **WHERE guard**: `UPDATE`/`DELETE` lacking a `WHERE` clause are refused (prevents whole-table
     mutation).
   - **bounded reads**: `sqlite_query` returns `fetchmany(100)` — no unbounded exfiltration.
   - **single-statement execution**: `cursor.execute` runs one statement, blocking classic
     `; DROP TABLE` multi-statement injection.
4. **Verify**: the final read result becomes the answer; a structured `Trace` records every
   statement, its class, the guard decision, and the DB response.

### 2.1 Safety argument
The dangerous operations in SQL are (a) destructive writes and (b) injection. (a) is contained by the
read-only-default + WHERE guards, both checked before `allow_write=True` ever reaches SQLite. (b) is
contained by parameter-free *single-statement* execution plus the write gate — an injected
`; DELETE …` is a second statement and will not execute. The agent's guard duplicates the tool's guard
deliberately (defense in depth): a bug in one layer does not open the hole.

## 3. Implementation
`app/agent.py` exposes `run_dbops(task, max_steps, allow_writes) -> Trace` and the FastAPI
`run_agent`. Real persistence is a SQLite file in the per-project sandbox (`tools.SANDBOX`). The DB
is real in every mode; only the NL→SQL step depends on the model.

## 4. Evaluation
`app/eval.py` measures functional correctness on a real DB **and** that the guards fire:

| Metric | Meaning |
|---|---|
| `roundtrip_ok` | CREATE+INSERT×2+COUNT returns 2 (real SQLite) |
| `read_ok` | SELECT returns the inserted rows |
| `guard_delete_blocked` | bare `DELETE` (no WHERE) refused |
| `guard_readonly_blocked` | a write under read-only mode refused |
| `classify_ok` | read/write/ddl classification correct |
| `e2e_agent_ok` | the full NL→SQL→execute path runs |

Run `python -m app.eval`. These pass **without** an API key because the SQL layer is real; only
planning quality needs the model.

## 5. Results (fill in)
| Mode | roundtrip | read | guards | e2e |
|---|---|---|---|---|
| mock | ✓ (deterministic planner) | ✓ | ✓ | ✓ |
| real | run `python -m app.eval` with a key | | | |

## 6. Limitations
- NL→SQL correctness on complex joins/aggregations is model-bound; the harness covers simple CRUD.
- Guards are syntactic (regex + single-statement). A semantically destructive but WHERE-qualified
  statement (`DELETE … WHERE 1=1`) is *allowed* — that is by design (it has a WHERE); add row-count
  previews/HITL (#39) for stronger protection.
- SQLite only; other engines need dialect-aware generation.

## 7. References
- Rajkumar et al. *Evaluating the Text-to-SQL Capabilities of LLMs.* 2022.
- Spider / WikiSQL text-to-SQL benchmarks.
- OWASP: SQL injection prevention (parameterization, least privilege).
- Related: **#39** HITL approval (row-count confirmation for writes), **#42** policy enforcement,
  **#07** error recovery.
