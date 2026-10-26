# Audit-Trail & Explainability Agent — Research Notes

> Project #43 · Category: Safety, Guardrails & HITL
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

When an agent does something surprising, we must be able to answer *what it did, why, and on what
basis* — and prove the record was not altered after the fact. Required for debugging, compliance,
and accountability.

## 2. Method — hash-chained, replayable event log

Every step is appended to a real SQLite table as an event `e_i = (kind, content, rationale)` with a
chained hash:

```
h_0    = SHA256("GENESIS" || kind_0 || content_0 || rationale_0)
h_i    = SHA256(h_{i-1}  || kind_i || content_i || rationale_i)
```

This is a Merkle/blockchain-style linked log. **Tamper evidence:** mutating any past
`content/rationale` (or reordering) makes the recomputed `h_i` diverge from the stored value, so
`verify()` — which recomputes the whole chain from GENESIS — returns False.

**Guarantees enforced in code:**
- *No silent steps*: a decision/action/output is appended to the chain as part of performing it; the
  run returns the chain, so an unlogged step cannot have "happened".
- *Explainability*: every event carries a `rationale`.
- *Replay*: the ordered `(kind, rationale)` sequence reconstructs the run.

## 3. Implementation

`app/agent.py`:
- `_append(seq, kind, content, rationale, prev_hash)` — compute `h_i`, INSERT into real SQLite.
- `verify()` — recompute the chain end-to-end; returns False on any break.
- `_tamper(seq)` — test helper that mutates a row to demonstrate detection.
- `run_audit(task)` — logs a decision (plan) → action (real `calculator`) → output, then verifies
  + builds the replay.

## 4. Evaluation

`app/eval.py`:

| Metric | Target | Meaning |
|---|---|---|
| `integrity_ok_rate` | 1.0 | clean runs verify True |
| `tamper_detected` | true | corrupting a committed event flips verify() to False |
| `replay_complete` | true | replay reconstructs every event |
| `rationale_present` | true | no event lacks a rationale (no silent steps) |

The tamper test **actually mutates** a committed SQLite row and re-verifies — a real integrity test.

## 5. Limitations
- Hash-chaining gives tamper-*evidence*, not tamper-*prevention*; combine with append-only/WORM
  storage + access control so an attacker cannot rewrite the whole chain and recompute hashes.
- For external verifiability add signatures (sign `h_n` with a private key) or anchor periodically.
- Content is truncated for storage; full payloads would need a separate blob store + PII redaction.

## 6. References
- Merkle trees; tamper-evident logging; transparency logs (e.g. Certificate Transparency).
- OpenTelemetry (ops tracing counterpart — project #48).
- Related: **#48** observability (ops traces), **#39/#42** (log HITL/policy decisions here), **#05**
  state machine (natural per-node logging point).
