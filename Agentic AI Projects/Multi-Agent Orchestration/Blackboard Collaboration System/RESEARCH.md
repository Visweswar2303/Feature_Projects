# Blackboard Collaboration System — Research Notes

> Project #31 · Category: Multi-Agent Orchestration

## 1. Problem statement
Some problems don't decompose into a fixed pipeline; different specialists should contribute
*whenever the current state lets them*. Can agents collaborate purely through a shared workspace,
with no fixed order and no supervisor?

## 2. Method — blackboard architecture
A shared **blackboard** `B` (structured state) plus a set of **knowledge sources** `KS_i`, each with a
**trigger predicate** `g_i(B)` and a producer that writes one field. A control loop (scheduler):
1. Compute the triggered set `{KS_i : g_i(B)}`.
2. Select one (fairness: round-robin) and let it write its field via a **CAS** update.
3. Repeat until a goal field exists (`solved`), no source triggers (`no_source`), or a cycle cap.

Coordination is entirely **data-driven**: the state decides who may act next (Hearsay-II style).

### 2.1 Guardrails
- **CAS-style versioned writes**: capture a field's version, write only if unchanged, else retry —
  no lost updates under concurrent contributors.
- **Termination**: `solved` / `no_source_triggered` / `max_cycles` — the loop always halts.
- **Fairness**: round-robin among triggered sources prevents starvation.
- **Contribution validation**: each producer writes exactly its declared field.

## 3. Implementation
`app/agent.py`: `run_blackboard(task, max_cycles) -> Trace`. Three sources — collector→analyst→
concluder — gated by predicates over the board (`facts`→`analysis`→`conclusion`). Versions tracked
per field. Mock mode deterministic.

## 4. Evaluation
`app/eval.py`: `convergence_rate`, `all_stages_rate`, `termination_rate`.

| Mode | convergence | all_stages | termination |
|---|---|---|---|
| mock | run `python -m app.eval` | | |
| real | (key) | | |

## 5. Limitations
- Harder to predict/debug than a pipeline; scheduler design matters.
- Single-process board here; a distributed board needs the concurrency store (#19).

## 6. References
- Erman et al. *Hearsay-II* blackboard architecture.
- Related: **#19** shared memory (CAS), **#27** supervisor (centralized contrast).
