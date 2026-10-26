# Streaming Agent with Interrupts — Research Notes

> Project #06 · Category: Agent Fundamentals
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Long agent runs are opaque and uninterruptible by default. Research question: can an agent stream
its progress as structured events AND be safely cancelled/paused/steered mid-run, such that
cancellation never leaves a half-applied side effect and steering influences the next step?

## 2. Method — step-boundary control

The loop is a generator that `yield`s an `Event` (thought / action / observation / control / final)
per boundary. An out-of-band mutable `control` dict is checked ONLY at well-defined boundaries:

- **Boundary 1 (pre-step)**: honor `cancel` (stop, nothing done), `steer` (inject guidance), `pause`.
- **Boundary 2 (pre-action)**: a second `cancel` check immediately before the side-effecting tool
  call — this is the **side-effect-safe cancel invariant**: a cancelled step emits no `action`
  event, so no tool ran.
- **Boundary 3 (post-step)**: `pause` returns (state is a clean checkpoint); clearing it resumes.

Because interruption is confined to boundaries, cancellation is deterministic and never races with a
side effect — the key correctness property.

## 3. Implementation (`app/agent.py`)
- `stream(task, max_steps, control) -> Iterator[Event]`; `Event(type, step, data, ts)`.
- Reasoning (LLM, no side effect) precedes the atomic action; the pre-action cancel check guarantees
  no tool runs on a cancelled step.
- `steer` pops guidance into the next thought; `pause` returns at a boundary.
- `run_agent` collects the stream and reports the final event + the full event list.

## 4. Evaluation (`app/eval.py`) — structural / key-independent

| Metric | Property tested |
|---|---|
| `cancel_stops` | cancel produces a clean `cancelled` final |
| `cancel_no_side_effect` | a cancelled run emits ZERO `action` events |
| `interrupt_latency_events` | events before the stop takes effect (boundary latency) |
| `steer_applied` | a steer control yields a steer control event |
| `pause_then_resume` | pause stops at a boundary; a cleared run completes |

`cancel_no_side_effect` is the headline test: it asserts the side-effect-safe invariant directly.
All metrics run without a key.

## 5. Results (key-independent; fill from your run)

| Metric | Expected |
|---|---|
| cancel_stops | True |
| cancel_no_side_effect | True |
| steer_applied | True |
| pause_then_resume | True |

## 6. Limitations
- Interruption granularity is one step (boundary latency ≤ 1 step), not token-level preemption.
- Side-effect safety covers *not-yet-started* actions; compensating a *started* multi-part effect
  needs transactions (out of scope here; see #49 recovery / #23 idempotency).
- This reference collects the generator synchronously; a production server streams it over SSE/WS.

## 7. References
- Cooperative cancellation / structured concurrency (cancellation at safe points).
- Server-Sent Events / WebSocket streaming for token+event delivery.
- Related: **#05** state machine (interruptible nodes), **#49** checkpoint/recovery (durable pause),
  **#41** injection (steer text is still untrusted user input).
