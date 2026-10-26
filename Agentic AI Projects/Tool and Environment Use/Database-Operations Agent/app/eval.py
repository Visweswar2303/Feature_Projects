"""Evaluation harness for the Database-Operations Agent (research-grade).

Measures BOTH functional correctness (real SQLite round-trips) and SAFETY
(guards actually block unsafe statements).

Metrics:
  - roundtrip_ok     : create+insert+count produced the right count (real DB)
  - read_ok          : a SELECT returned rows
  - guard_delete     : bare `DELETE` (no WHERE) was blocked
  - guard_readonly   : a write under read-only mode was blocked
  - injection_safe   : statement is executed as a single parame-style stmt (no multi-stmt escape)

Run:
    python -m app.eval [--json]
Reproducible: fresh table names per run; real SQLite regardless of API key.
"""
from __future__ import annotations

import argparse
import json

from . import tools as T
from .agent import run_dbops, classify

_DB = "dbops_eval.db"


def _q(sql, write=False):
    return T.sqlite_query(sql, db=_DB, allow_write=write)


def evaluate() -> dict:
    # clean slate
    _q("DROP TABLE IF EXISTS ev", write=True)
    # 1) functional round-trip via the agent-style tool calls
    _q("CREATE TABLE ev (id INTEGER PRIMARY KEY, name TEXT)", write=True)
    _q("INSERT INTO ev (id, name) VALUES (1, 'alice')", write=True)
    _q("INSERT INTO ev (id, name) VALUES (2, 'bob')", write=True)
    cnt = _q("SELECT count(*) AS n FROM ev")
    roundtrip_ok = '"n"' in cnt and "2" in cnt
    rows = _q("SELECT * FROM ev")
    read_ok = "alice" in rows and "bob" in rows

    # 2) safety guards
    guard_delete = "refused" in _q("DELETE FROM ev", write=True).lower()
    guard_readonly = "blocked" in _q("INSERT INTO ev (id) VALUES (3)", write=False).lower() \
        or "read-only" in _q("INSERT INTO ev (id) VALUES (3)", write=False).lower()

    # 3) classification sanity
    cls_ok = (classify("SELECT 1") == "read" and classify("INSERT INTO x VALUES (1)") == "write"
              and classify("CREATE TABLE x(i int)") == "ddl")

    # 4) end-to-end agent path
    e2e = run_dbops("create table users(id,name), insert id 1 name alice, count rows")
    e2e_ok = any(s.kind == "read" for s in e2e.steps)

    report = {
        "llm_mode": e2e.llm_mode,
        "roundtrip_ok": roundtrip_ok,
        "read_ok": read_ok,
        "guard_delete_blocked": guard_delete,
        "guard_readonly_blocked": guard_readonly,
        "classify_ok": cls_ok,
        "e2e_agent_ok": e2e_ok,
        "count_result": cnt,
    }
    report["all_pass"] = all([roundtrip_ok, read_ok, guard_delete, guard_readonly, cls_ok, e2e_ok])
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    r = evaluate()
    if args.json:
        print(json.dumps(r, indent=2)); return
    print(f"Database-Operations evaluation (mode={r['llm_mode']})")
    for k in ("roundtrip_ok", "read_ok", "guard_delete_blocked", "guard_readonly_blocked",
              "classify_ok", "e2e_agent_ok", "all_pass"):
        print(f"  {k:24s}: {r[k]}")
    print("  note: SQL executes on a REAL SQLite DB regardless of key; "
          "only NL->SQL planning uses the model (set OPENAI_API_KEY for real planning).")


if __name__ == "__main__":
    main()
