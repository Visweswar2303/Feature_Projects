"""Sandboxed Execution Agent — research-grade, faithful implementation.

Runs agent-generated / user-supplied code inside a REAL isolation boundary
(T.run_python = a separate OS process launched with `python -I`, a temp cwd, and
a hard wall-clock timeout). On top of that OS boundary this agent adds a
STATIC capability policy checked BEFORE execution:

  - deny network      (socket, urllib, requests, http.client, smtplib)
  - deny host FS writes outside the sandbox (open(...,'w') on absolute/parent paths)
  - deny process/exec escapes (os.system, subprocess, os.exec*, ctypes)

Default-deny posture: only code passing the policy is sent to the sandbox; the
sandbox itself still contains anything the static check misses (timeouts, isolated
process). This mirrors README #40 (capability broker + resource quotas).

Works offline and real; execution is real regardless of LLM mode.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Sandboxed Execution Agent"
AGENT_DESC = "Runs code in a real isolated subprocess behind a capability policy (deny network/FS-escape/exec)."

_llm = LLMClient()

# Capability denylist: patterns that violate the sandbox's allowed capabilities.
_CAP_DENY = [
    (r"\bimport\s+socket\b|\bsocket\.", "network: socket"),
    (r"\bimport\s+urllib\b|urllib\.request|\brequests\b|http\.client|httpx", "network: http client"),
    (r"\bsmtplib\b|\bftplib\b", "network: mail/ftp"),
    (r"\bos\.system\b|\bsubprocess\b|\bos\.exec|\bpty\b", "process: exec/spawn escape"),
    (r"\bctypes\b|\bcffi\b", "native: ctypes escape"),
    (r"open\(\s*['\"]\s*/|open\(\s*['\"][A-Za-z]:|\.\./", "filesystem: path escape / absolute write"),
    (r"\b__import__\b", "dynamic import escape"),
]

MAX_TIMEOUT_S = 8  # research-fixed; the real guard lives in T.run_python


@dataclass
class Step:
    index: int
    phase: str                  # policy | execute
    detail: str
    allowed: bool = True


@dataclass
class Trace:
    task: str
    code: str = ""
    steps: list[Step] = field(default_factory=list)
    answer: str | None = None
    denied_capability: str | None = None
    llm_mode: str = "mock"


def capability_check(code: str) -> tuple[bool, str]:
    for pat, why in _CAP_DENY:
        if re.search(pat, code):
            return False, why
    return True, ""


_CODE_HINT = re.compile(r"```|^\s*(print|import|from|def|class|for|while|with|open|if)\b"
                        r"|[A-Za-z_][\w.]*\s*\(", re.M)


def _looks_like_code(task: str) -> bool:
    """A task is 'pasted code' if it reads like Python rather than a NL question."""
    t = task.strip()
    if "```" in t:
        return True
    # NL questions end in '?' or start with a question word -> not code
    if t.endswith("?") or re.match(r"(?i)^(what|how|why|who|when|where|which|compute|calculate|find)\b", t):
        return False
    return bool(_CODE_HINT.search(t))


def _gen_code(task: str) -> str:
    """Ask the LLM for code; in mock mode synthesize a safe deterministic snippet.
    If the task clearly IS code (pasted snippet / fenced block), run it verbatim so
    the capability policy + sandbox are exercised on exactly that code."""
    if _looks_like_code(task):
        m = re.search(r"```(?:python)?\n(.*?)```", task, re.S)
        return (m.group(1) if m else task).strip()
    res = _llm.complete(
        "Write a short, self-contained Python snippet that solves the task and prints the result. "
        "No network, no file writes outside the current dir, no subprocess. Output ONLY code.",
        task)
    if res.mock:
        expr = re.sub(r"[^0-9+\-*/(). ]", "", task).strip()
        return f"print({expr or '2**10'})"
    code = res.text
    m = re.search(r"```(?:python)?\n(.*?)```", code, re.S)
    return (m.group(1) if m else code).strip()


def run_sandboxed(task: str, max_steps: int = 8) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    code = _gen_code(task)
    tr.code = code

    ok, why = capability_check(code)
    tr.steps.append(Step(0, "policy", f"capability check: {'pass' if ok else 'DENY ('+why+')'}", ok))
    if not ok:
        tr.denied_capability = why
        tr.answer = f"Execution denied by capability policy ({why}). Code was NOT run."
        return tr

    out = T.run_python(code, timeout_s=MAX_TIMEOUT_S)  # REAL isolated subprocess + timeout
    tr.steps.append(Step(1, "execute", f"ran in isolated subprocess (timeout={MAX_TIMEOUT_S}s)"))
    tr.answer = out
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_sandboxed(user_input, max_steps=max_steps)
    return {"answer": tr.answer, "code": tr.code,
            "steps": [asdict(s) for s in tr.steps],
            "denied_capability": tr.denied_capability, "llm_mode": tr.llm_mode}
