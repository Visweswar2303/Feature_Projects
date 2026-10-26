# Background / Daemon Agent — Research Notes

> Project #35 · Category: Autonomous & Long-Horizon
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Many useful agents should run **unattended** — triggered by a schedule or an event feed — rather than
in a live chat. Two hard requirements follow: (a) **durability** — state must survive process
restarts so the agent resumes exactly where it left off and never reprocesses work; (b) **safe
unattended action** — with no human watching in real time, irreversible actions must not fire
autonomously.

## 2. Method — the wake cycle
The daemon is modeled as a sequence of discrete **wakes**. Each wake:
1. **Load** durable state: a monotonic **cursor** `c` (last processed item id) from real SQLite.
2. **Perceive** new items: `{ i ∈ feed : i.id > c }`.
3. **Act** on a bounded number of items. For each item, a **risk classifier** decides:
   - low-risk → execute (an LLM worker handles it);
   - risky/irreversible → **defer** to a `review_queue` table for asynchronous human approval
     (project #39), never auto-executed.
4. **Advance** the cursor idempotently to the last handled id and **persist**.

Because perception is strictly `id > c` and the cursor is persisted, **re-running processes only new
items** — the defining durability property. This is the agentic analogue of an idempotent consumer
with a committed offset (cf. Kafka consumer offsets).

## 3. Implementation
`app/agent.py`: `wake(feed, max_items) -> WakeTrace` and the `run_agent` entrypoint (supports a
`"reset"` command). State lives in two **real SQLite** tables (`daemon_state` cursor, `review_queue`).
The risk classifier is a keyword guard over an irreversible-verb set (`delete/pay/refund/email/…`);
swap in an LLM/risk-model classifier for nuance (project #39). A fixed deterministic `_FEED` makes
the durability property testable offline.

## 4. Evaluation
`app/eval.py` runs **two consecutive wakes** and checks:

| Metric | mock (offline) |
|---|---|
| no_reprocessing (ids disjoint across wakes) | True |
| cursor_monotone | True |
| risky_deferred (risky items → review queue) | True |
| coverage (all items handled across wakes) | True |

Verified trace: wake-1 processed items {1,2}, deferred {3 refund}, cursor→3; wake-2 processed {4},
deferred {5 send-email}, cursor→5. No item handled twice. The cursor persists in real SQLite
independent of LLM mode.

## 5. Limitations
- Keyword risk classification is coarse (false pos/neg); production needs the #39 classifier + a
  dead-man's-switch/heartbeat and per-wake rate caps (described in README, partially modeled here).
- Single feed source; real daemons multiplex schedule + events + webhooks.
- No distributed locking — one daemon instance assumed; multi-instance needs a leased cursor.

## 6. References
- Idempotent-consumer / committed-offset pattern (e.g., Kafka consumer groups).
- Temporal / durable-execution workflow engines (durability model).
- Related: **#39** HITL Approval (the review queue consumer), **#49** Checkpointing (richer durable
  state), **#37** Goal-Pursuing Monitor (event-condition acting).
