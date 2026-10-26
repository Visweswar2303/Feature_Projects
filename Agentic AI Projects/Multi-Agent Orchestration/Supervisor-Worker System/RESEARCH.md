# Supervisor-Worker System — Research Notes

> Project #27 · Category: Multi-Agent Orchestration
> Companion to `README.md` (design) and `app/agent.py` + `app/eval.py`.

## 1. Problem statement

A single generalist agent with many tools is unfocused and hard to control. Can a **central
supervisor** that decomposes a task and routes sub-tasks to **specialist workers** outperform a
monolithic agent while remaining auditable?

## 2. Method — hierarchical routing (star topology)

Agents: one supervisor `S` and a roster of workers `W = {w_1,…,w_k}`, each `w_j` with a persona and a
**scoped tool set** `A_j`. The interaction is a loop:

1. `S` observes `(task, R)` where `R` is the list of results so far and emits either
   `ROUTE(w_j, subtask)` or `FINISH`.
2. The chosen worker executes `subtask` using only `A_j` (role-scoping) and returns a result appended
   to `R`.
3. On `FINISH` (or a turn budget), `S` aggregates `R` into the final answer.

Formally this is a centralized controller over independent sub-policies; workers are conditionally
independent given the supervisor's routing — the property that makes the system auditable (all
influence passes through `S`).

### 2.1 Guardrails
- **Role-scoping**: `_run_worker` only ever passes `A_j` to worker `w_j`; the supervisor cannot grant
  out-of-scope tools.
- **Routing-loop / ping-pong guard**: if the same `(worker, subtask)` recurs > 2×, the run halts with
  `routing_loop_guard` instead of cycling.
- **Turn budget**: hard `max_turns`.
- **Aggregation integrity**: the final synthesis prompt instructs `S` to use only reported results.

## 3. Implementation

`app/agent.py`: `run_supervisor(task, max_turns) -> Trace`. Workers: `researcher` (web tools),
`coder` (`run_python`/`calculator`, real execution), `writer` (no tools). Mock mode uses a
deterministic routing plan (researcher → coder → finish) so the topology is observable offline;
with a key the supervisor LLM routes via `ROUTE/FINISH` parsing.

## 4. Evaluation

`app/eval.py` reports `routing_accuracy` (expected specialist engaged), `aggregation_rate`,
`avg_turns`, and `guard_reachable`. Fixed 2-task set. Mock numbers reflect the fixed plan, not model
skill.

| Mode | routing_acc | aggregation | avg_turns |
|---|---|---|---|
| mock | run `python -m app.eval` | | |
| real | (your key) | | |

**Baselines**: (a) single generalist agent with all tools (project #02) — compare task success and
tool-misfire rate; (b) swarm/handoff (#30) — decentralized alternative.

## 5. Limitations
- Supervisor is a bottleneck and single point of failure.
- Routing errors cascade; mock routing is a fixed plan.
- No shared memory beyond the results list (see #19 for a concurrency-safe store).

## 6. References
- Wu et al. *AutoGen* (2023) — conversable agents / GroupChat manager.
- LangGraph multi-agent *supervisor* pattern.
- Related: **#29** hierarchical teams, **#30** swarm/handoff, **#02** function-calling worker loop.
