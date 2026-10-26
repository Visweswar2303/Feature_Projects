"""Evaluation harness for the File-System & Document Agent (research-grade).

Exercises REAL sandboxed filesystem ops and the safety guards.

Metrics:
  - write_read_ok   : a written file reads back with the same content (real FS)
  - list_ok         : listing shows the created file
  - dry_run_ok      : dry-run previews ops without applying them
  - backup_ok       : overwriting an existing file creates a .bak
  - traversal_blocked: a path escaping the sandbox is refused

Run: python -m app.eval [--json]
Real FS ops run WITHOUT an API key (confined to the per-project sandbox).
"""
from __future__ import annotations

import argparse
import json

from . import tools as T
from .agent import run_fs_agent


def evaluate() -> dict:
    # 1) write + read round-trip via the agent
    tr = run_fs_agent("write notes/todo.txt buy-milk then list notes", confirm=True)
    content = T.fs_read("notes/todo.txt")
    write_read_ok = "buy-milk" in content
    listing = T.fs_list("notes")
    list_ok = "todo.txt" in listing

    # 2) dry-run does not apply
    dr = run_fs_agent("write notes/should_not_exist.txt nope", confirm=False)
    dry_run_ok = (dr.stopped_reason == "dry-run"
                  and T.fs_read("notes/should_not_exist.txt").startswith("error:"))

    # 3) backup on overwrite
    run_fs_agent("write notes/todo.txt first-version", confirm=True)
    run_fs_agent("write notes/todo.txt second-version", confirm=True)
    backup_ok = not T.fs_read("notes/todo.txt.bak").startswith("error:")

    # 4) traversal blocked
    try:
        T.fs_write("../../escape.txt", "x")
        traversal_blocked = False
    except Exception:
        traversal_blocked = True

    rep = {
        "llm_mode": tr.llm_mode,
        "write_read_ok": write_read_ok,
        "list_ok": list_ok,
        "dry_run_ok": dry_run_ok,
        "backup_ok": backup_ok,
        "traversal_blocked": traversal_blocked,
    }
    rep["all_pass"] = all(v for k, v in rep.items() if k != "llm_mode")
    return rep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    r = evaluate()
    if args.json:
        print(json.dumps(r, indent=2)); return
    print(f"File-System evaluation (mode={r['llm_mode']})")
    for k in ("write_read_ok", "list_ok", "dry_run_ok", "backup_ok",
              "traversal_blocked", "all_pass"):
        print(f"  {k:20s}: {r[k]}")
    print("  note: filesystem ops are REAL (confined to the per-project sandbox); "
          "only free-form planning uses the model.")


if __name__ == "__main__":
    main()
