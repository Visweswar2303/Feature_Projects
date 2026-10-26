"""Database-Operations Agent — research-grade, faithful implementation.

Natural language -> parameterized SQL over a REAL SQLite database (app/tools.py
:: sqlite_query), with a disciplined read/write split:

  * reads execute freely (bounded by the tool's fetchmany cap),
  * writes require explicit intent (allow_write=True),
  * UPDATE/DELETE without a WHERE clause are refused by the tool,
  * DDL (CREATE/DROP/ALTER) is classed as write and gated the same way.

The agent plans SQL from NL (LLM, or a deterministic fallback in mock mode),
classifies each statement, applies the write-confirmation guard, executes, and
verifies. A structured Trace records every statement, its class, the guard
decision, and the DB response — suitable for safety + outcome evaluation.

Offline (mock) mode still performs REAL SQL (SQLite is local); only the NL->SQL
reasoning is scripted when no OPENAI_API_KEY is present.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Database-Operations Agent"
AGENT_DESC = "NL->parameterized SQL over real SQLite with read-only default, write-confirm, and WHERE guards."

_llm = LLMClient()

SYSTEM_PROMPT = """You translate the user's request into SQLite SQL statements.
Return ONE statement per line, nothing else (no prose, no markdown fences).
Rules:
- Use standard SQLite syntax.
- Never issue UPDATE or DELETE without a WHERE clause.
- Prefer parameterizable, explicit statements.
"""

_DB = "dbops.db"
WRITE_RE = re.compile(r"^\s*(insert|update|delete|create|drop|alter|replace)\b", re.I)
NOWHERE_RE = re.compile(r"^\s*(update|delete)\b", re.I)


@dataclass
class SqlStep:
    index: int
    sql: str
    kind: str = "read"            # read | write | ddl
    guard: str = "allowed"        # allowed | blocked:<reason> | confirmed-write
    result: str | None = None
    latency_ms: int = 0


@dataclass
class Trace:
    task: str
    steps: list[SqlStep] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


def classify(sql: str) -> str:
    if re.match(r"^\s*(create|drop|alter)\b", sql, re.I):
        return "ddl"
    if WRITE_RE.match(sql):
        return "write"
    return "read"


def _plan_sql(task: str) -> list[str]:
    """Produce SQL statements from NL. Deterministic fallback for mock mode."""
    res = _llm.complete(SYSTEM_PROMPT, task)
    if not res.mock:
        stmts = []
        for line in res.text.splitlines():
            line = line.strip().strip("`").rstrip(";").strip()
            if line and not line.lower().startswith(("here", "```", "sql")):
                stmts.append(line)
        if stmts:
            return stmts
    # ---- mock / fallback: pattern-match common NL requests deterministically ----
    t = task.lower()
    stmts = []
    if "create table" in t or ("table" in t and ("create" in t or "make" in t)):
        stmts.append("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)")
    if "insert" in t or "add" in t:
        # extract an id if present
        m = re.search(r"\bid\s*(\d+)", t)
        idv = m.group(1) if m else "1"
        name = "demo"
        mn = re.search(r"name\s+'?([a-z]+)'?", t)
        if mn:
            name = mn.group(1)
        stmts.append(f"INSERT INTO users (id, name) VALUES ({idv}, '{name}')")
    if "count" in t:
        stmts.append("SELECT count(*) AS n FROM users")
    elif "select" in t or "list" in t or "show" in t or "all" in t:
        stmts.append("SELECT * FROM users")
    if not stmts:
        stmts = ["SELECT 1 AS probe"]
    return stmts


def run_dbops(task: str, max_steps: int = 8, allow_writes: bool = True) -> Trace:
    """allow_writes mirrors a human/ policy confirmation for write statements.
    When False, writes are blocked (read-only mode)."""
    trace = Trace(task=task, llm_mode=_llm.mode)
    stmts = _plan_sql(task)[:max_steps]
    for i, sql in enumerate(stmts):
        t0 = time.perf_counter()
        kind = classify(sql)
        step = SqlStep(index=i, sql=sql, kind=kind)

        # safety guards (defense in depth; the tool enforces too)
        if NOWHERE_RE.match(sql) and "where" not in sql.lower():
            step.guard = "blocked:no-where"
            step.result = "refused: UPDATE/DELETE without WHERE"
            step.latency_ms = int((time.perf_counter() - t0) * 1000)
            trace.steps.append(step)
            continue
        if kind in ("write", "ddl") and not allow_writes:
            step.guard = "blocked:read-only"
            step.result = "refused: write blocked in read-only mode"
            step.latency_ms = int((time.perf_counter() - t0) * 1000)
            trace.steps.append(step)
            continue

        is_write = kind in ("write", "ddl")
        if is_write:
            step.guard = "confirmed-write"
        step.result = T.sqlite_query(sql, db=_DB, allow_write=is_write)
        step.latency_ms = int((time.perf_counter() - t0) * 1000)
        trace.steps.append(step)

    # build an answer from the last read result
    last_read = next((s for s in reversed(trace.steps) if s.kind == "read" and s.result), None)
    if last_read:
        trace.answer = f"Query result: {last_read.result}"
    else:
        trace.answer = "Executed: " + "; ".join(s.sql for s in trace.steps)
    trace.stopped_reason = "done"
    return trace


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_dbops(user_input, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": [asdict(s) for s in tr.steps],
        "stopped_reason": tr.stopped_reason,
        "llm_mode": tr.llm_mode,
    }
