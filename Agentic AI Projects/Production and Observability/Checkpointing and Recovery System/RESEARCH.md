# Checkpointing & Recovery System — Research Notes

> Project #49 · Category: Production and Observability
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Long/expensive agent runs must survive crashes and restarts, resume exactly where they stopped, and
**not re-apply side effects** on resume (the "resumed and charged twice" bug). Debugging also benefits
from rewinding to an earlier state.

## 2. Method
Model the run as a sequence of nodes. After each node, serialize the full state and persist a
**versioned checkpoint** `(thread, seq, node, state_blob)`. On restart:
1. **Load** the latest checkpoint for the thread.
2. **Reconcile side effects idempotently**: each externally-visible effect has an `effect_id`;
   before applying, check an `effects` ledger — if present, skip. This guarantees exactly-once
   application across crash/resume.
3. **Resume** from `seq+1`.

**Time-travel**: because checkpoints are versioned, loading `state@seq=k` yields a rewind point for
branching/debugging.

## 3. Implementation
`app/agent.py` persists to **real sqlite** (`checkpoints` + `side_effects` tables in the per-project
sandbox). The demo runs nodes `gather → compute → commit → finish`, **crashes after `commit` (seq 2)**,
then resumes from the last good checkpoint and finishes. The `commit` node's side effect
(`commit-result`) is guarded by `_apply_effect`, so re-execution after resume **skips** it — proven
by `commit_count == 1`. `_load_at(seq)` implements rewind.

## 4. Evaluation
`app/eval.py` asserts: `final_done` (run completed post-resume), `commit_applied_once`
(`commit_count == 1`, idempotent), and `rewind_ok`.

| Check | Expected |
|---|---|
| final_done | True |
| commit_applied_once | True (count == 1) |
| rewind_ok | True |

All checks are key-independent (real sqlite persistence).

## 5. Limitations
- State is serialized wholesale (base64 JSON); large state would want incremental/diff checkpoints.
- Mid-side-effect crashes (effect partially applied) are reconciled by a ledger marker; truly atomic
  effects need transactional/saga coordination (README §9).
- Single-process demo; distributed checkpointing is future work.

## 6. References
- Durable workflow engines (Temporal, AWS Step Functions); LangGraph checkpointers / time-travel.
- Idempotency keys (Stripe API design).
- Related: **#39** HITL (durable pause), **#35** daemon (cursor persistence), **#05** state machine.
