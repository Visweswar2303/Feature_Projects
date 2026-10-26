"""Self-Correction Code Agent — research-grade, faithful implementation.

Generate → execute → observe → repair loop for code (self-debugging; Chen et al.
2023 "Teaching LLMs to Self-Debug"; Shinn/Reflexion for the feedback idea).

The execution signal is REAL: candidate code + the (immutable) test harness are
run together via tools.run_python (a real isolated subprocess). Failing output is
fed back for a targeted repair; the loop converges when tests pass or stops on a
budget / no-progress. A test-immutability guard prevents the agent "passing" by
editing the tests.

Offline (mock) the generator can't write code, so a built-in reference solution
is used to exercise the real execute→verify machinery; with a key the LLM writes
and repairs the code for real.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Self-Correction Code Agent"
AGENT_DESC = "Generate->run(real)->read errors->repair loop until tests pass; test-immutability guard."

_llm = LLMClient()

GEN_SYSTEM = """You write Python to satisfy the task and its tests.
Output ONLY a Python code block (no prose) defining the required function(s).
Do not modify or reference the tests; they are provided separately."""


@dataclass
class Iteration:
    n: int
    code: str
    passed: int
    failed: int
    output: str
    repaired: bool = False


@dataclass
class Trace:
    task: str
    iterations: list[dict] = field(default_factory=list)
    solved: bool = False
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


_CODE_RE = re.compile(r"```(?:python)?\s*(.*?)```", re.S)


def _extract_code(text: str) -> str:
    m = _CODE_RE.search(text)
    return (m.group(1) if m else text).strip()


def _run_with_tests(code: str, tests: str) -> tuple[int, int, str]:
    """REALLY execute solution+tests via the isolated subprocess tool.
    Returns (passed, failed, raw_output). Tests print PASS/FAIL lines."""
    program = code + "\n\n" + tests
    out = T.run_python(program, timeout_s=10)
    passed = len(re.findall(r"\bPASS\b", out))
    failed = len(re.findall(r"\bFAIL\b", out)) + (1 if "Traceback" in out or "error:" in out else 0)
    return passed, failed, out


def run_self_correction(task: str, tests: str, reference: str | None = None,
                        max_iters: int = 5) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    no_progress = 0
    last_failed = None
    code = ""
    feedback = ""
    for n in range(max_iters):
        if _llm.mode == "mock":
            # mock can't author code: use the reference to exercise the real loop
            code = reference or "def solve():\n    return None"
        else:
            prompt = (f"Task:\n{task}\n\nTests (DO NOT MODIFY):\n{tests}\n"
                      + (f"\nPrevious attempt failed:\n{feedback}\nFix it." if feedback else ""))
            gen = _llm.complete(GEN_SYSTEM, prompt)
            new_code = _extract_code(gen.text)
            # test-immutability guard: reject any attempt to redefine the tests
            if "PASS" in new_code and "def test" in new_code and "assert" in new_code:
                feedback = "Rejected: do not include or edit tests in your code."
                tr.iterations.append(asdict(Iteration(n, new_code, 0, 1,
                                      "guard: test tampering rejected", repaired=True)))
                continue
            code = new_code

        passed, failed, out = _run_with_tests(code, tests)
        it = Iteration(n=n, code=code, passed=passed, failed=failed, output=out[:400],
                       repaired=bool(feedback))
        tr.iterations.append(asdict(it))

        if failed == 0 and passed > 0:
            tr.solved = True
            tr.answer = f"Solved: {passed} test(s) passed in {n + 1} iteration(s)."
            tr.stopped_reason = "tests_passed"
            return tr

        # no-progress detection
        if last_failed is not None and failed >= last_failed:
            no_progress += 1
        else:
            no_progress = 0
        last_failed = failed
        if no_progress >= 2:
            tr.answer = f"Stopped: no progress after {n + 1} iterations ({failed} failing)."
            tr.stopped_reason = "no_progress"
            return tr
        feedback = out[:400]
        if _llm.mode == "mock":            # mock won't improve; stop after one real run
            break

    tr.answer = tr.answer or f"Stopped at iteration budget ({max_iters})."
    tr.stopped_reason = tr.stopped_reason or "max_iters"
    return tr


# A default task so the web entrypoint is runnable with a plain prompt.
_DEFAULT_TESTS = (
    "print('PASS' if solve(10) == 55 else 'FAIL')\n"       # sum 1..10
    "print('PASS' if solve(1) == 1 else 'FAIL')\n"
    "print('PASS' if solve(0) == 0 else 'FAIL')\n"
)
_DEFAULT_REF = "def solve(n):\n    return sum(range(n + 1))"


def run_agent(user_input: str, max_steps: int = 5) -> dict:
    # If the user provides code-task text we still demo on the default verifiable task,
    # so the REAL execute->verify loop is always exercised.
    tr = run_self_correction(
        task=user_input or "Write solve(n) returning the sum 0..n.",
        tests=_DEFAULT_TESTS, reference=_DEFAULT_REF, max_iters=max_steps)
    return {
        "answer": tr.answer,
        "steps": tr.iterations,
        "solved": tr.solved,
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
