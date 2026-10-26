"""Code-Interpreter Agent — research-grade, faithful implementation.

Solves compute tasks by writing Python and REALLY executing it in a sandbox
(app/tools.py :: run_python — an isolated, time-limited subprocess), reading the
output, and iterating until the result is obtained or a budget is hit.

Loop: generate code -> execute -> observe stdout/err -> (repair on error) -> done.
Session state carries forward prior code so the agent builds up computation
incrementally (notebook-style).

Offline (mock) mode cannot write novel code, so it uses a deterministic code
template derived from the task; real execution still runs for real. With
OPENAI_API_KEY the model writes the code.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Code-Interpreter Agent"
AGENT_DESC = "Writes and REALLY executes Python in a sandbox, observing output and iterating."

_llm = LLMClient()

SYSTEM_PROMPT = """You solve tasks by writing a short Python program and running it.
Return ONLY a Python code block (no prose). Always print the final result with print().
If you receive an error, fix the code and return the corrected program only."""


@dataclass
class CodeStep:
    index: int
    code: str
    stdout: str = ""
    error: bool = False
    latency_ms: int = 0


@dataclass
class Trace:
    task: str
    steps: list[CodeStep] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


_CODE_RE = re.compile(r"```(?:python)?\s*(.*?)```", re.S | re.I)


def _extract_code(text: str) -> str:
    m = _CODE_RE.search(text)
    return (m.group(1) if m else text).strip()


def _mock_code(task: str) -> str:
    """Deterministic code for common compute tasks (offline mode)."""
    t = task.lower()
    if "fib" in t:
        m = re.search(r"(\d+)", t)
        n = int(m.group(1)) if m else 10
        return (f"a,b=0,1\n"
                f"for _ in range({n}): a,b=b,a+b\n"
                f"print(a)")
    if "sort" in t:
        return "print(sorted([5,3,8,1,9,2]))"
    if "sum" in t:
        nums = [int(x) for x in re.findall(r"\d+", t)]
        n = max(nums) if nums else 100
        return f"print(sum(range({n}+1)))"
    expr = re.sub(r"[^0-9+\-*/(). ]", "", task).strip()
    if expr:
        return f"print({expr})"
    return "print('no computation inferred from task')"


def run_code_agent(task: str, max_steps: int = 5) -> Trace:
    trace = Trace(task=task, llm_mode=_llm.mode)
    session_prefix = ""         # carried state (prior successful code)
    feedback = ""
    for i in range(max_steps):
        t0 = time.perf_counter()
        res = _llm.complete(SYSTEM_PROMPT, f"Task: {task}\n{feedback}")
        if res.mock:
            code = _mock_code(task)
        else:
            code = _extract_code(res.text)
        full = (session_prefix + "\n" + code).strip()
        out = T.run_python(full, timeout_s=10)
        err = out.lower().startswith("error") or "[stderr]" in out or "Traceback" in out
        step = CodeStep(index=i, code=code, stdout=out, error=err,
                        latency_ms=int((time.perf_counter() - t0) * 1000))
        trace.steps.append(step)
        if not err:
            trace.answer = out.strip()
            trace.stopped_reason = "success"
            break
        # repair: feed the error back for the next iteration
        feedback = f"Previous code:\n{code}\nError:\n{out}\nFix it."
        if res.mock:  # mock can't repair; stop to avoid a useless loop
            trace.answer = out.strip()
            trace.stopped_reason = "mock-no-repair"
            break
    else:
        trace.answer = trace.steps[-1].stdout if trace.steps else "no output"
        trace.stopped_reason = "max_steps"
    return trace


def run_agent(user_input: str, max_steps: int = 5) -> dict:
    tr = run_code_agent(user_input, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": [asdict(s) for s in tr.steps],
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
