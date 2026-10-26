# Code-Interpreter Agent — Research Notes

> Project #21 · Category: Tool & Environment Use
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
LLMs are unreliable at precise arithmetic, data wrangling, and algorithmic computation when they
"think" through it in text. Delegating computation to a **real code executor** turns an unreliable
latent computation into an exact, verifiable one. Research question: does a generate→execute→observe→
repair loop with real execution feedback reliably converge to correct results?

## 2. Method — execution-grounded iteration
The policy is a loop whose feedback signal is **real program output**, not model self-judgment:

1. **Generate**: model writes a short Python program that `print()`s the result (mock mode uses a
   deterministic template per task family: fib / sum / sort / arithmetic).
2. **Execute**: `tools.run_python` runs the code in a fresh, isolated subprocess (`python -I`, temp
   cwd, wall-clock timeout) — a real OS process boundary.
3. **Observe**: capture stdout/stderr; detect errors (`Traceback`, non-zero signal, `[stderr]`).
4. **Repair**: on error, feed the failing code + error text back and regenerate (bounded by
   `max_steps`). Session state (`session_prefix`) can carry prior code forward for incremental build-up.
5. **Stop**: on first clean run (`success`), or at the step budget.

The key property (vs. pure chain-of-thought): the correctness signal is **ground truth from the
interpreter**, so the loop converges rather than hallucinating a plausible-but-wrong number.

### 2.1 Safety
Generated code is untrusted. `run_python` enforces: separate process, isolated interpreter mode,
temporary working directory inside the per-project sandbox, and a hard timeout (kills infinite
loops). This is an OS-process boundary suitable for trusted/dev use; for hostile code, swap in a
container/microVM (project #40). Network is not granted by the tool environment.

## 3. Implementation
`app/agent.py::run_code_agent(task, max_steps) -> Trace`. Each `CodeStep` records the code, stdout,
error flag, and latency. Real execution happens in **every** mode; only code authorship depends on
the model.

## 4. Evaluation
`app/eval.py` runs three real compute tasks and checks stdout against gold values:

| Task | Gold | Mechanism |
|---|---|---|
| 10th Fibonacci | 55 | real loop executed |
| Σ 0..100 | 5050 | real `sum(range())` |
| sort list | `[1, 2, 3, 5, 8, 9]` | real `sorted()` |

`pass_rate`, `avg_steps`, and `real_exec_all` are reported. These **pass without an API key** because
execution is real and the mock templates are correct — demonstrating the execution-grounding claim
independent of model quality. With a key, the model authors the programs.

## 5. Results (fill in)
| Mode | pass_rate | avg_steps | real_exec |
|---|---|---|---|
| mock | 1.0 (deterministic templates) | ~1.0 | ✓ |
| real | run `python -m app.eval` with a key | | ✓ |

## 6. Limitations
- Offline pass_rate reflects template correctness + the executor, not model code-writing skill.
- `run_python` is process-isolated, not a hardened sandbox (see #40 for untrusted code).
- No persistent kernel across HTTP requests (session state is within one run); a long-lived kernel
  would enable true notebook semantics.
- No package availability guarantees beyond the host interpreter's stdlib + installed libs.

## 7. References
- Gao et al. *PAL: Program-aided Language Models.* 2022.
- Chen et al. *Program of Thoughts.* 2022.
- OpenAI Code Interpreter / Advanced Data Analysis (product precedent).
- Related: **#11** Self-Correction Code (test-driven repair), **#40** Sandboxed Execution, **#07** Error Recovery.
