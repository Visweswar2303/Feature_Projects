# Error-Recovery Agent — Research Notes

> Project #07 · Category: Agent Fundamentals
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Real tools fail — timeouts, rate limits, bad arguments, empty/malformed results. A naive agent
crashes, loops, or hallucinates around the gap. Research question: does an explicit failure taxonomy
with a bounded, type-specific recovery policy raise task completion under faults without infinite
retries or duplicated side effects?

## 2. Method — classify → recover → bound

Each tool result is classified into `FailureType ∈ {SUCCESS, TRANSIENT, BAD_ARGS, PERMANENT, EMPTY}`.
A recovery policy maps the type to an action:

| Type | Recovery |
|---|---|
| TRANSIENT | retry with exponential backoff (idempotent calls only) |
| BAD_ARGS | LLM arg-repair, then re-call |
| PERMANENT / EMPTY | switch to a declared alternative tool |
| SUCCESS | return |

Two guards bound the loop: a **poison detector** (identical `(tool, arg, type)` seen twice → stop,
no infinite retry) and an **idempotency gate** (non-idempotent calls are not blindly retried). All
recovery is bounded by `retry_budget`.

## 3. Implementation (`app/agent.py`)
- `FailureType` enum + `classify(result)` (pattern-based on real tool error strings).
- `recover_call(tool, arg, trace, retry_budget, inject)` — the recovery sub-loop; `inject` is a
  fault injector hook for deterministic testing.
- `TOOL_META` declares idempotency + alternatives per tool; `_repair_args` uses the LLM (with an
  offline deterministic fallback) to fix bad arguments.
- Exponential backoff is accounted (simulated sleep duration recorded, not slept, so eval is fast).

## 4. Evaluation (`app/eval.py`) — fault-injected, key-independent

A deterministic **fault injector** forces each failure type (no flaky network needed), so recovery
is reproducibly measurable:

| Metric | Definition |
|---|---|
| `recovery_rate` | recoverable scenarios that reached SUCCESS |
| `correct_classification` | injected fault labeled correctly |
| `poison_stop_works` | an always-identical failure stops (no infinite loop) |

Scenarios: transient-then-ok (retry), bad-args (repair), permanent (alternative tool), plus a poison
scenario. All run without a key (arg-repair uses the offline fallback in mock mode).

## 5. Results (key-independent; fill from your run)

| Metric | Expected |
|---|---|
| recovery_rate | ~1.0 on the recoverable scenarios |
| correct_classification | ~1.0 |
| poison_stop_works | True |

## 6. Limitations
- Classification is pattern-based on error strings; a learned classifier would generalize better.
- Alternatives are statically declared per tool.
- `run_python`/network idempotency is assumed true here; real non-idempotent calls (payments) need a
  status-check before retry (see #23 idempotency keys).

## 7. References
- Reliability patterns: retry with exponential backoff + jitter, circuit breaker, idempotency keys.
- Related: **#02** Function-Calling (the loop recovery wraps), **#23** API orchestration (idempotent
  writes), **#39** HITL escalation for unrecoverable actions.
