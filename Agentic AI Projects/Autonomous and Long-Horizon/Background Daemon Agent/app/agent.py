"""Background / Daemon Agent — research-grade implementation.

A long-running agent modeled as discrete WAKES: each run_agent call is one wake
that (1) loads durable state (a cursor) from REAL SQLite, (2) perceives new work
items since the cursor, (3) does a bounded unit of work, (4) defers any risky /
irreversible action to a review-queue table instead of executing it unattended,
and (5) advances the cursor idempotently and persists. Re-running processes only
NEW items — no reprocessing — which is the core durability property.

Safe unattended operation: only low-risk actions auto-run; risky ones are queued
for asynchronous human review (see project #39). Works offline (mock) and real.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Background / Daemon Agent"
AGENT_DESC = "Wake-driven agent with durable SQLite cursor and risky-action deferral."

_llm = LLMClient()

_DB = "daemon.db"
_RISKY = ("delete", "pay", "refund", "email", "send", "drop", "wire", "transfer", "deploy")

# A simulated inbound feed (in production: email/tickets/metrics). Deterministic
# so the no-reprocessing property is testable.
_FEED = [
    {"id": 1, "text": "label ticket about login bug"},
    {"id": 2, "text": "summarize weekly report"},
    {"id": 3, "text": "refund order O9 for $500"},      # risky -> defer
    {"id": 4, "text": "tag newsletter signup"},
    {"id": 5, "text": "send password reset email to user"},  # risky -> defer
]


@dataclass
class WakeTrace:
    wake_at: float
    cursor_before: int
    cursor_after: int
    processed: list[dict] = field(default_factory=list)
    deferred: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    llm_mode: str = "mock"


def _ensure_tables() -> None:
    T.sqlite_query("CREATE TABLE IF NOT EXISTS daemon_state(k TEXT PRIMARY KEY, v TEXT)",
                   db=_DB, allow_write=True)
    T.sqlite_query("CREATE TABLE IF NOT EXISTS review_queue("
                   "item_id INTEGER, action TEXT, reason TEXT, ts REAL)",
                   db=_DB, allow_write=True)


def _get_cursor() -> int:
    row = T.sqlite_query("SELECT v FROM daemon_state WHERE k='cursor'", db=_DB)
    try:
        rows = json.loads(row)["rows"]
        return int(rows[0][0]) if rows else 0
    except Exception:
        return 0


def _set_cursor(n: int) -> None:
    # upsert without relying on sqlite UPSERT syntax portability
    T.sqlite_query(f"DELETE FROM daemon_state WHERE k='cursor'", db=_DB, allow_write=True)
    T.sqlite_query(f"INSERT INTO daemon_state VALUES ('cursor','{n}')", db=_DB, allow_write=True)


def _is_risky(text: str) -> bool:
    return any(w in text.lower() for w in _RISKY)


def wake(feed: list[dict] | None = None, max_items: int = 3) -> WakeTrace:
    """One wake: process up to max_items NEW feed items since the cursor."""
    _ensure_tables()
    feed = feed if feed is not None else _FEED
    cursor = _get_cursor()
    tr = WakeTrace(wake_at=time.time(), cursor_before=cursor, cursor_after=cursor,
                   llm_mode=_llm.mode)

    new_items = [it for it in feed if it["id"] > cursor][:max_items]
    for it in new_items:
        if _is_risky(it["text"]):
            # defer to review queue — never auto-execute unattended
            safe = it["text"].replace("'", "''")
            T.sqlite_query(
                f"INSERT INTO review_queue VALUES ({it['id']}, '{safe}', "
                f"'risky: needs human approval', {time.time()})",
                db=_DB, allow_write=True)
            tr.deferred.append(it)
            tr.steps.append({"item": it["id"], "action": "deferred_to_review", "text": it["text"]})
        else:
            # safe work: let the model handle it (bounded, low-risk)
            out = _llm.complete(
                "You are a background worker. Do this low-risk task and report one line.",
                it["text"])
            tr.processed.append({"id": it["id"], "result": out.text[:160]})
            tr.steps.append({"item": it["id"], "action": "processed",
                             "result": out.text[:120]})
        tr.cursor_after = it["id"]       # idempotent advance

    _set_cursor(tr.cursor_after)         # persist durable cursor
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    # user_input may optionally reset the daemon; "reset" clears cursor + queue
    if user_input.strip().lower() == "reset":
        _ensure_tables()
        _set_cursor(0)
        T.sqlite_query("DELETE FROM review_queue WHERE item_id >= 0", db=_DB, allow_write=True)
    tr = wake(max_items=min(3, max_steps))
    return {
        "answer": f"Wake complete: processed {len(tr.processed)}, "
                  f"deferred {len(tr.deferred)} risky action(s) to review queue. "
                  f"Cursor {tr.cursor_before} -> {tr.cursor_after}.",
        "steps": tr.steps,
        "processed": tr.processed,
        "deferred": tr.deferred,
        "cursor": {"before": tr.cursor_before, "after": tr.cursor_after},
        "llm_mode": tr.llm_mode,
    }
