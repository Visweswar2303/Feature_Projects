# Shared-Memory Multi-Session Agent — Research Notes

> Project #19 · Category: Memory & State
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Multi-agent systems and a user's parallel sessions need **shared state**, but naive sharing causes
races, **lost updates**, stale reads, and cross-scope leakage. Research question: how do we let many
writers share a store safely without a global lock that kills concurrency?

## 2. Method — optimistic concurrency control (CAS) + scopes
Each record carries a `version`. Writes use **compare-and-set**:

```
write(key, value, expected_version):
    commit  iff  current_version == expected_version   (then version += 1)
    else    raise ConflictError
```

A conflicting writer **re-reads and retries** (bounded, `write_with_retry`). This is optimistic
concurrency control (Kung & Robinson, 1981): no locks on the read path; conflicts are detected at
commit and resolved by retry. It guarantees **no lost updates** — two writers who both read `v1`
cannot both silently commit; the second sees the version moved and recomputes.

**Access scopes** restrict each agent to keys in `global` or its own scope; a `view(agent, scope)`
returns only authorized records — giving **isolation** between agents/tenants.

Guarantees delivered: no lost updates, read-your-writes, scope isolation.

## 3. Implementation
- **Real persistence**: `shared_kv(key, value, version, scope, updated_by)` in SQLite via
  `app/tools.py`.
- `read`/`write` (CAS)/`write_with_retry`/`view`; `ConflictError` on version mismatch.
- Entirely **deterministic and key-independent** — no LLM in the concurrency path (correctness is a
  property of the protocol, not the model).

## 4. Evaluation (`app/eval.py`)
Simulates two agents reading the same version then both incrementing a counter:

| Metric | Meaning |
|---|---|
| `no_lost_update` | both increments land (counter 0 → 2), not 0 → 1 |
| `conflict_detected` | the stale write raised `ConflictError` (CAS firing) |
| `read_your_writes` | a read after a write returns the new value + version |
| `scope_isolation` | an agent is denied a key outside its scope |

Deterministic + key-independent.

## 5. Results

| Mode | no_lost_update | conflict_detected | read_your_writes | scope_isolation |
|---|---|---|---|---|
| offline | _run `python -m app.eval`_ | | | |

## 6. Limitations
- Simulated concurrency is sequential-but-interleaved (reads then writes), which faithfully exercises
  the CAS path; true OS-thread contention would use the same protocol and SQLite's transactions.
- High write contention on one key degrades to many retries — a mergeable CRDT or per-field versioning
  would reduce conflicts.
- Scope model is single-level (global/own); a real ACL system is richer.
- No multi-key transactions (atomic updates across keys) — a known extension.

## 7. References
- Kung, Robinson. *On Optimistic Methods for Concurrency Control.* ACM TODS, 1981.
- Multi-version concurrency control (MVCC); CRDTs (Shapiro et al., 2011) for mergeable state.
- Related: **#27–#33** multi-agent systems (consumers of shared memory), **#31** Blackboard, **#43** audit.
