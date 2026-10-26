# Task-Success Benchmark Runner — Research Notes

> Project #45 · Category: Agent Evaluation
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
To compare agents/models objectively we need a reproducible "does it work?" number across many
tasks, with **deterministic success checks** and **environment isolation** so results are
trustworthy (no state leaking from one task into the next).

## 2. Method
A benchmark suite is a set of tasks `{(id, category, prompt, solver, success_check)}`. For each task:
1. **Provision/reset** an isolated environment (here: a dedicated sqlite table, dropped between tasks).
2. **Run** the solver (real tools).
3. **Check** success with a deterministic, tool-backed predicate on the real artifact.
4. **Teardown/reset** before the next task.

Pass rate `= (1/N) Σ 1[check_i]`, reported overall and per category. Isolation integrity is tracked
explicitly (`reset_ok`). A timeout/step-cap breach counts as failure.

## 3. Implementation
`app/agent.py` ships 3 real tasks:
- **coding**: compute fib(20) via `run_python` → check contains `6765`.
- **math**: `calculator("24*7+100")` → check `== 268`.
- **data**: create a 3-row table and `SELECT COUNT(*)` via real sqlite → check `== 3`.

`_reset()` drops the benchmark table between tasks (isolation). All checks are key-independent —
they run on the real tools, so `python -m app.eval` reports genuine pass/fail without any API key.

## 4. Evaluation
`app/eval.py` prints pass rate, per-category rates, isolation status, and per-task detail.

| Task | Category | Check | Expected |
|---|---|---|---|
| fib20 | coding | output contains 6765 | PASS |
| arith | math | output == 268 | PASS |
| sqlcount | data | COUNT(*) == 3 | PASS |

Expected: **3/3 pass**, `isolation_ok=True`.

## 5. Limitations
- Success checks can be incomplete or gamed; they verify the artifact, not the method (pair with
  trajectory eval #44).
- Small suite; real benchmarking needs many tasks and seeds.
- Isolation here is table-level, not full-process sandboxing (see #40 for stronger isolation).

## 6. References
- AgentBench (Liu et al. 2023), WebArena (Zhou et al. 2023), SWE-bench (Jimenez et al. 2024),
  τ-bench (Yao et al. 2024).
- Related: **#44** trajectory eval, **#46** agent-as-judge, **#40** sandbox, **#47** profiler.
