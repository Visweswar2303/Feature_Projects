"""Checkpointing & Recovery System — research-grade.

Durably persists agent state to REAL sqlite after each step (versioned,
base64-JSON blobs). Demonstrates: crash mid-run, RESUME from the last good
checkpoint, idempotent side-effect reconciliation (a side effect already
applied is not re-applied), and time-travel REWIND to an earlier version.

All persistence is real (sqlite in the per-project sandbox); works offline.
"""
from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Checkpointing & Recovery System"
AGENT_DESC = "Versioned sqlite checkpoints with crash-resume, idempotent side-effect reconcile, and time-travel rewind."

_llm = LLMClient()

THREAD_TABLE = "checkpoints"
EFFECTS_TABLE = "side_effects"


def _init() -> None:
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {THREAD_TABLE}("
                   "thread TEXT, seq INTEGER, node TEXT, state TEXT, ts REAL)", allow_write=True)
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {EFFECTS_TABLE}("
                   "thread TEXT, effect_id TEXT)", allow_write=True)


def _save(thread: str, seq: int, node: str, state: dict) -> None:
    blob = base64.b64encode(json.dumps(state).encode()).decode()
    T.sqlite_query(
        f"INSERT INTO {THREAD_TABLE} VALUES ('{thread}', {seq}, '{node}', '{blob}', {time.time()})",
        allow_write=True)


def _load_latest(thread: str) -> tuple[int, dict] | None:
    r = T.sqlite_query(
        f"SELECT seq, state FROM {THREAD_TABLE} WHERE thread='{thread}' ORDER BY seq DESC")
    try:
        rows = json.loads(r)["rows"]
    except Exception:
        return None
    if not rows:
        return None
    seq, blob = rows[0]
    return seq, json.loads(base64.b64decode(blob).decode())


def _load_at(thread: str, seq: int) -> dict | None:
    r = T.sqlite_query(
        f"SELECT state FROM {THREAD_TABLE} WHERE thread='{thread}' AND seq={seq} ORDER BY seq")
    try:
        rows = json.loads(r)["rows"]
        return json.loads(base64.b64decode(rows[0][0]).decode()) if rows else None
    except Exception:
        return None


def _effect_done(thread: str, eid: str) -> bool:
    r = T.sqlite_query(
        f"SELECT COUNT(*) AS n FROM {EFFECTS_TABLE} WHERE thread='{thread}' AND effect_id='{eid}'")
    try:
        return json.loads(r)["rows"][0][0] > 0
    except Exception:
        return False


def _apply_effect(thread: str, eid: str) -> str:
    """Idempotent side effect: only applies if not already recorded."""
    if _effect_done(thread, eid):
        return f"skip (already applied: {eid})"
    T.sqlite_query(f"INSERT INTO {EFFECTS_TABLE} VALUES ('{thread}', '{eid}')", allow_write=True)
    return f"applied {eid}"


NODES = ["gather", "compute", "commit", "finish"]


def _run_from(thread: str, state: dict, start_idx: int, crash_at: int | None, steps: list) -> dict:
    for i in range(start_idx, len(NODES)):
        node = NODES[i]
        if node == "gather":
            state["data"] = T.calculator("24*7+100")
        elif node == "compute":
            state["result"] = state.get("data")
        elif node == "commit":
            # the side effect we must not double-apply on resume
            eff = _apply_effect(thread, "commit-result")
            state["commit"] = eff
            steps.append({"node": node, "effect": eff})
        elif node == "finish":
            state["done"] = True
        state["seq"] = i
        _save(thread, i, node, state)
        steps.append({"node": node, "seq": i, "saved": True})
        if crash_at is not None and i == crash_at:
            steps.append({"event": "CRASH", "after_seq": i})
            raise RuntimeError(f"simulated crash after seq {i}")
    return state


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _init()
    thread = "demo"
    # clean slate for a deterministic demo
    T.sqlite_query(f"DELETE FROM {THREAD_TABLE} WHERE thread='{thread}'", allow_write=True)
    T.sqlite_query(f"DELETE FROM {EFFECTS_TABLE} WHERE thread='{thread}'", allow_write=True)
    steps: list = []

    # phase 1: run and crash right after 'commit' (seq 2)
    state = {"seq": -1}
    try:
        _run_from(thread, state, 0, crash_at=2, steps=steps)
    except RuntimeError:
        pass

    # phase 2: resume from last good checkpoint
    loaded = _load_latest(thread)
    resume_seq = loaded[0] if loaded else -1
    resume_state = loaded[1] if loaded else {"seq": -1}
    steps.append({"event": "RESUME", "from_seq": resume_seq})
    final = _run_from(thread, resume_state, resume_seq + 1, crash_at=None, steps=steps)

    # verify commit applied exactly once (idempotency)
    r = T.sqlite_query(
        f"SELECT COUNT(*) AS n FROM {EFFECTS_TABLE} WHERE thread='{thread}' AND effect_id='commit-result'")
    commit_count = json.loads(r)["rows"][0][0]

    # time-travel: rewind to seq 1
    rewound = _load_at(thread, 1)

    answer = (f"Crashed after commit (seq2), resumed from seq{resume_seq}, completed "
              f"(done={final.get('done')}). Side effect 'commit-result' applied exactly "
              f"{commit_count} time(s) (idempotent). Rewind to seq1 state: {rewound is not None}.")
    return {"answer": answer, "steps": steps,
            "commit_count": commit_count, "final_done": bool(final.get("done")),
            "rewind_ok": rewound is not None, "llm_mode": _llm.mode}
