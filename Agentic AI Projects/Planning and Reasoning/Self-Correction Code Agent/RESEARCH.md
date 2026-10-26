# Self-Correction Code Agent — Research Notes

> Project #11 · Category: Planning & Reasoning
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

LLM-written code frequently fails on first attempt. Unlike open-ended reasoning, code has a
**ground-truth signal**: execution. Question: can an agent reliably converge to correct code by
*running it, reading the errors/test output, and repairing iteratively* — and how many iterations
does it take?

## 2. Method — generate → execute → repair

A closed loop with a real environment oracle:
```
code_0 ← Generate(task, tests)
for n in 1..K:
    (passed, failed, out) ← Execute(code ⊕ tests)     # REAL subprocess
    if failed == 0 and passed > 0: return SOLVED
    if no_progress(failed): return STOPPED
    code ← Repair(task, tests, feedback=out)
```
The repair step conditions the next generation on the actual failure output (self-debugging). The
oracle is `tools.run_python` — a real isolated subprocess, so the pass/fail signal is trustworthy,
not model self-judgment.

### 2.1 Guards
- **Test-immutability guard**: a candidate that redefines/embeds the test asserts is rejected — the
  agent cannot "pass" by editing tests. (README Guardrails Internals.)
- **No-progress stop**: if the failing-test count doesn't decrease across two iterations, stop.
- **Iteration + execution-time budgets**: `max_iters`, and `run_python`'s subprocess timeout kills
  infinite loops in generated code.

## 3. Implementation
- `run_self_correction(task, tests, reference, max_iters) -> Trace` with `Iteration` records
  (code, passed, failed, output, repaired).
- `_run_with_tests` concatenates candidate + immutable tests and executes them for real; PASS/FAIL
  lines and tracebacks are parsed into counts.
- Mock mode substitutes a reference solution to exercise the real execute→verify machinery offline
  (so the loop and metrics are demonstrable without a key); with a key the model authors and repairs.

## 4. Evaluation

`app/eval.py` — three coding tasks (sum, reverse, Fibonacci), each with a real test harness:

| Metric | Definition |
|---|---|
| `pass_rate` | fraction of tasks with green tests at stop |
| `avg_iterations` | mean repair iterations |
| `real_execution` | always `True` (subprocess) |

**Measured offline (real execution):** `pass_rate = 1.0`, `avg_iterations = 1.0` on the reference
solutions — confirming the execute→verify loop and test parsing work end-to-end. With a key,
`pass@k-iterations` becomes a genuine measurement of the model's coding+repair ability (set
`--max-iters` to study the pass@1 → pass@k curve).

## 5. Results

| Mode | pass_rate | avg_iterations |
|---|---|---|
| mock (reference through real loop) | 1.0 | 1.0 |
| real (your key) | run `python -m app.eval` | |

## 6. Limitations
- Needs good tests; coverage gaps let wrong code pass.
- `run_python` is an OS-process boundary, not a hardened sandbox — for untrusted generation use #40.
- Some bugs need human insight the repair loop won't find within budget.

## 7. References
- Chen et al. *Teaching Large Language Models to Self-Debug.* 2023 / arXiv:2304.05128.
- Shinn et al. *Reflexion.* 2023 (verbal feedback; project #10).
- Madaan et al. *Self-Refine.* 2023.
- Related: **#10** Reflexion, **#21** Code-Interpreter, **#40** Sandboxed Execution.
