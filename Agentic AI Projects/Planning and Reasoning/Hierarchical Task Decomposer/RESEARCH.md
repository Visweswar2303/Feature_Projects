# Hierarchical Task Decomposer — Research Notes

> Project #12 · Category: Planning & Reasoning
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Some goals are too large for a single plan or context window. **Hierarchical decomposition** asks:
can we solve a complex goal by recursively splitting it into a tree of smaller sub-tasks, solving the
leaves, and aggregating bottom-up — while bounding recursion and avoiding scope creep?

## 2. Method — recursive decompose → solve → aggregate

```
solve(task, depth):
    if depth ≥ D or nodes ≥ N or seen(task):   # budget / cycle guard → treat as leaf
        return solve_leaf(task)
    subs ← Decompose(task)                      # [] if atomic
    if subs == []: return solve_leaf(task)
    results ← [ solve(s, depth+1) for s in subs ]
    return Aggregate(task, results)
```
A task is either **atomic** (solved directly by the LLM/tool) or **compound** (decomposed into 2–4
independent sub-tasks forming a DAG). Results propagate up through `Aggregate`. This is the
least-to-most / decomposed-prompting pattern, structurally an HTN-style recursion.

### 2.1 Guards
- **Depth bound** `D` and **node budget** `N` cap the tree (branch-explosion guard).
- **Cycle/repeat guard**: a normalized task description seen before is not re-decomposed (prevents
  infinite recursion on self-similar splits).
- Leaves containing arithmetic are solved by the **real** `calculator` tool, so aggregation is
  verifiable offline.

## 3. Implementation
- `run_decomposer(goal, max_depth, max_nodes) -> Trace`; `TaskNode` records (kind, children, result,
  depth).
- `_decompose` (LLM, or deterministic split on "and"/";" offline), `_solve_leaf` (real calculator or
  LLM), bottom-up aggregation.
- Mock mode deterministically splits multi-part arithmetic and solves each part for real — exercising
  recursion, aggregation, and the depth bound without a key.

## 4. Evaluation

`app/eval.py` on multi-part arithmetic tasks:

| Metric | Definition |
|---|---|
| `aggregation_correct` | fraction where every sub-part's real result appears in the aggregate |
| `depth_bound_ok` | fraction of runs respecting `max_depth` |
| `avg_nodes` | mean sub-task nodes created |

Because the sub-tasks execute for real, `aggregation_correct` is a genuine offline check that
decomposition + bottom-up combination preserve correctness. Open-ended decomposition quality needs a
key.

## 5. Results

| Mode | aggregation_correct | depth_bound_ok | avg_nodes |
|---|---|---|---|
| mock (real arithmetic leaves) | run `python -m app.eval` | 1.0 | — |
| real (your key) | | | |

## 6. Limitations
- A poor top-level decomposition cascades errors downward.
- Aggregation can blur fine detail for open-ended tasks.
- Independent-subtask assumption; true cross-subtask dependencies need the DAG scheduler of #29.

## 7. References
- Zhou et al. *Least-to-Most Prompting.* 2022.
- Khot et al. *Decomposed Prompting.* 2023.
- Classical HTN planning (Erol, Hendler, Nau).
- Related: **#08** Plan-and-Execute, **#29** Hierarchical Agent Teams (decompose management too),
  **#44** trajectory eval.
