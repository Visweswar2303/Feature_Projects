# Scalable Agent Runtime — Research Notes

> Project #50 · Category: Production and Observability
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
A single agent process does not scale to many users. Production serving needs **bounded concurrency**,
**per-tenant fairness** (no tenant starves others), **runaway-session termination** (a session that
blows its budget must not degrade the service), **admission control / backpressure**, and **graceful
drain** on deploy.

## 2. Method
- **Bounded pool**: a worker pool of size `max_workers` caps total in-flight work (backpressure =
  queued futures wait for a slot).
- **Per-tenant fairness**: an in-flight counter per tenant; a session is admitted only if the tenant
  is below `per_tenant_cap`, else `rejected_fairness`. This prevents one tenant monopolizing workers.
- **Runaway kill**: each session is guarded by a step quota `STEP_QUOTA` and a wall-clock quota
  `TIME_QUOTA_S`; exceeding either terminates the session (`killed_runaway`).
- **Graceful drain**: `drain()` flips a flag so no new sessions are admitted while in-flight ones
  finish.

## 3. Implementation
`app/agent.py::Runtime` uses a real `concurrent.futures.ThreadPoolExecutor(max_workers)`. `_acquire`/
`_release` maintain per-tenant in-flight counts under a lock. `_run_session` does real per-session
work (a few `_llm.complete` calls + a real `calculator` tool call) and enforces the quotas. The demo
floods tenant A with sessions plus one **runaway** (`R1`, 99 steps) to show the quota kill.

## 4. Evaluation
`app/eval.py` asserts bounded concurrency, the runaway is killed at the quota, normal sessions
complete, and every submitted session resolves.

| Check | Expected |
|---|---|
| killed_runaway ≥ 1 | True |
| runaway_capped_at_quota | True (steps ≤ STEP_QUOTA+1) |
| all_sessions_resolved | True |

All checks are key-independent (real threads + real tool call).

## 5. Limitations
- Threads give concurrency, not hard isolation; production would use processes/containers per session
  (pair with sandbox #40) and a durable queue instead of in-memory futures.
- Runaway kill is cooperative (checked at step boundaries); true preemption needs process termination.
- Fairness is a simple per-tenant cap; weighted fair queuing is future work.

## 6. References
- Workflow/queue engines (Temporal, Celery, SQS + workers); Kubernetes HPA autoscaling.
- Fair scheduling / backpressure (reactive systems).
- Related: **#40** sandbox (per-session isolation), **#49** checkpointing (drain + resume),
  **#48** observability (per-session tracing).
