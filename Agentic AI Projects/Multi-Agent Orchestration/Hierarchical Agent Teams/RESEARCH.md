# Hierarchical Agent Teams — Research Notes

> Project #29 · Category: Multi-Agent Orchestration

## 1. Problem statement
A single supervisor over many workers (project #27) becomes a bottleneck and loses focus on large
tasks. Can **nested delegation** — teams with their own sub-supervisors — scale orchestration while
bounding depth and preventing cross-team interference?

## 2. Method — nested star topology
A top supervisor `S_0` splits the task into team-scoped sub-tasks and delegates to sub-supervisors
`S_1^{(t)}` (one per team `t`). Each `S_1^{(t)}` manages its own workers `w^{(t)}_j` (scoped tools),
rolls up their outputs, and returns a team result to `S_0`, which aggregates. Delegation is strictly
top-down and acyclic, which guarantees termination (no deadlock) and makes the recursion a tree.

### 2.1 Guardrails
- **Depth cap** `depth_limit`: recursion/nesting cannot exceed it (`depth_reached` tracked).
- **Team-scoped state**: a worker only sees its team's sub-task; cross-team needs route through the
  parent, so one team cannot read/write another's state.
- **Per-team worker scoping**: each worker gets only its declared tools.

## 3. Implementation
`app/agent.py`: `run_hierarchy(task, depth_limit) -> Trace` with a flat node list carrying `level`
(0 top, 1 sub-supervisor, 2 worker). Two teams: `research_team` (web tools) and `compute_team`
(`run_python`/`calculator`, real). Mock mode is deterministic.

## 4. Evaluation
`app/eval.py`: `both_teams_rate`, `depth_bound_rate`, `rollup_rate`.

| Mode | both_teams | depth_bound | rollup |
|---|---|---|---|
| mock | run `python -m app.eval` | | |
| real | (key) | | |

**Baseline**: flat supervisor (#27) on the same task — compare coherence and whether a single
supervisor saturates.

## 5. Limitations
- Coordination overhead; errors compound across levels; harder to debug than flat.
- Two fixed teams here; dynamic team formation is future work.

## 6. References
- LangGraph *hierarchical agent teams*.
- Related: **#27** supervisor-worker, **#12** hierarchical task decomposition, **#19** shared memory.
