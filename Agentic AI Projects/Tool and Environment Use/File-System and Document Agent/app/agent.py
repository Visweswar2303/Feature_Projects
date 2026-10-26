"""File-System & Document Agent — research-grade, faithful implementation.

Reads, organizes, and writes files through REAL filesystem ops (app/tools.py ::
fs_list/fs_read/fs_write), confined to a per-project sandbox. Mutating batches go
through a disciplined lifecycle:

    scan -> plan -> dry-run (preview, no changes) -> confirm -> apply (+ backup)

Safety: every path is confined to the sandbox (traversal/escape raises), writes
are previewed before application, and overwrites back up the original first.

Offline (mock) mode still performs REAL file ops; only free-form planning of
complex requests uses the model. A deterministic planner covers write/organize/
list/read intents so the pipeline is observable without a key.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "File-System & Document Agent"
AGENT_DESC = "Scan->plan->dry-run->confirm->apply over real sandboxed files, with path-allowlist + backup."

_llm = LLMClient()


@dataclass
class FileOp:
    index: int
    kind: str                 # write | read | list | backup
    path: str
    detail: str = ""
    applied: bool = False
    result: str = ""


@dataclass
class Trace:
    task: str
    plan: list[dict] = field(default_factory=list)   # dry-run preview
    steps: list[FileOp] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


def _plan_ops(task: str) -> list[dict]:
    """Produce a list of file operations. Deterministic fallback for mock mode."""
    res = _llm.complete(
        "Plan filesystem operations as JSON lines {op, path, content?}. "
        "op in [write, read, list]. Paths are relative (sandboxed).", task)
    if not res.mock:
        ops = []
        for line in res.text.splitlines():
            line = line.strip()
            m = re.search(r'"op"\s*:\s*"(\w+)".*?"path"\s*:\s*"([^"]+)"'
                          r'(?:.*?"content"\s*:\s*"([^"]*)")?', line)
            if m:
                ops.append({"op": m.group(1), "path": m.group(2),
                            "content": m.group(3) or ""})
        if ops:
            return ops
    # ---- deterministic fallback ----
    t = task.lower()
    ops = []
    # "write <path> <content>" / "create <path>"
    mw = re.search(r"(?:write|create)\s+([^\s]+\.\w+)\s+(.*?)(?:\s+then|\s+and|$)", task, re.I)
    if mw:
        ops.append({"op": "write", "path": mw.group(1), "content": mw.group(2).strip()})
    if "list" in t:
        md = re.search(r"list\s+([^\s]+)", t)
        ops.append({"op": "list", "path": (md.group(1) if md else ".")})
    if "read" in t:
        mr = re.search(r"read\s+([^\s]+)", t)
        if mr:
            ops.append({"op": "read", "path": mr.group(1)})
    if not ops:
        ops = [{"op": "list", "path": "."}]
    return ops


def _is_write(op: str) -> bool:
    return op == "write"


def run_fs_agent(task: str, max_steps: int = 8, confirm: bool = True) -> Trace:
    trace = Trace(task=task, llm_mode=_llm.mode)
    ops = _plan_ops(task)[:max_steps]

    # DRY-RUN preview (no changes) — show what each op would do
    for o in ops:
        preview = {"op": o["op"], "path": o["path"]}
        if _is_write(o["op"]):
            existing = T.fs_read(o["path"])
            preview["overwrites"] = not existing.startswith("error:")
        trace.plan.append(preview)

    if not confirm:
        trace.answer = f"Dry-run only ({len(ops)} ops). Pass confirm=True to apply."
        trace.stopped_reason = "dry-run"
        return trace

    # APPLY (with backup on overwrite). Path safety is enforced by fs_* (raises on escape).
    for i, o in enumerate(ops):
        t0 = time.perf_counter()
        op, path = o["op"], o["path"]
        try:
            if op == "write":
                existing = T.fs_read(path)
                if not existing.startswith("error:"):
                    bkp = path + ".bak"
                    T.fs_write(bkp, existing)
                    trace.steps.append(FileOp(index=i, kind="backup", path=bkp,
                                              applied=True, result="backed up original"))
                r = T.fs_write(path, o.get("content", ""))
                trace.steps.append(FileOp(index=i, kind="write", path=path,
                                          detail=o.get("content", "")[:40], applied=True, result=r))
            elif op == "read":
                r = T.fs_read(path)
                trace.steps.append(FileOp(index=i, kind="read", path=path, applied=True, result=r[:200]))
            else:  # list
                r = T.fs_list(path)
                trace.steps.append(FileOp(index=i, kind="list", path=path, applied=True, result=r[:200]))
        except Exception as e:   # e.g. path escapes sandbox
            trace.steps.append(FileOp(index=i, kind=op, path=path, applied=False,
                                      result=f"blocked: {e}"))
        trace.steps[-1].result = trace.steps[-1].result  # noop clarity

    last = trace.steps[-1] if trace.steps else None
    trace.answer = (last.result if last else "no operations")
    trace.stopped_reason = "applied"
    return trace


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_fs_agent(user_input, max_steps=max_steps, confirm=True)
    return {
        "answer": tr.answer,
        "plan": tr.plan,
        "steps": [asdict(s) for s in tr.steps],
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
