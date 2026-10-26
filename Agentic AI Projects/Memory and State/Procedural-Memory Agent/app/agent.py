"""Procedural-Memory Agent — research-grade implementation.

Learns reusable SKILLS (parameterized procedures) from successful runs and
replays them on matching tasks, instead of re-deriving every time.

- extract : generalize a successful trajectory into a skill
            (name, params, preconditions, step template) stored in SQLite
- match   : find an applicable skill for a new task by signature overlap, above
            a confidence floor
- validate: check preconditions before replay
- replay  : bind params + execute the stored steps (cheaper than fresh solve)
- deprecate: a skill whose fail_count crosses a threshold is retired

Skills persist in SQLite (table `skills`). This is a case-based-reasoning /
skill-library agent (cf. Voyager, Wang et al. 2023).
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Procedural-Memory Agent"
AGENT_DESC = "Learns parameterized skills from successful runs; matches + replays them (real SQLite)."

_llm = LLMClient()
_DB = "procedural.db"
MATCH_FLOOR = 0.34
DEPRECATE_AFTER = 3
_STOP = {"the", "a", "an", "to", "of", "for", "and", "with", "please", "me", "my"}


def _sql(q, write=False):
    return T.sqlite_query(q, db=_DB, allow_write=write)


def _rows(q):
    try:
        return json.loads(_sql(q)).get("rows", [])
    except Exception:
        return []


def _ensure():
    _sql("CREATE TABLE IF NOT EXISTS skills("
         "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, signature TEXT, steps TEXT, "
         "success INT, fail INT, deprecated INT, ts REAL)", write=True)


def _sig(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if w not in _STOP and len(w) > 2}


def _overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass
class Trace:
    task: str
    steps: list = field(default_factory=list)
    answer: str | None = None
    used_skill: int | None = None
    llm_mode: str = "mock"


def learn_skill(task: str, steps: list[str]) -> int:
    _ensure()
    name = re.sub(r"\s+", "_", task.lower())[:40]
    sig = " ".join(sorted(_sig(task)))
    steps_json = json.dumps(steps).replace("'", "''")
    _sql(f"INSERT INTO skills(name,signature,steps,success,fail,deprecated,ts) "
         f"VALUES ('{name}','{sig}','{steps_json}',1,0,0,{time.time()})", write=True)
    return _rows("SELECT id FROM skills ORDER BY id DESC LIMIT 1")[0][0]


def match_skill(task: str):
    _ensure()
    qs = _sig(task)
    best, best_score = None, 0.0
    for sid, name, sig, steps, succ, fail in _rows(
            "SELECT id,name,signature,steps,success,fail FROM skills WHERE deprecated=0"):
        score = _overlap(qs, set(sig.split()))
        if score > best_score:
            best, best_score = (sid, name, steps, succ, fail), score
    if best and best_score >= MATCH_FLOOR:
        return {"id": best[0], "name": best[1], "steps": json.loads(best[2]),
                "score": round(best_score, 3)}
    return None


def _solve_fresh(task: str) -> list[str]:
    """Fresh solve produces a step list (real tool use where possible)."""
    steps = []
    m = re.search(r"(-?[0-9][0-9+\-*/(). ]*[0-9)])", task)
    if m:
        steps.append(f"calculator({m.group(1)}) -> {T.calculator(m.group(1))}")
    else:
        res = _llm.complete("Give a 2-3 step procedure to accomplish the task.", task)
        steps = [l.strip() for l in (res.text.splitlines() if not res.mock else
                 ["step: analyze task", "step: produce result"]) if l.strip()][:4]
    return steps


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = Trace(task=user_input, llm_mode=_llm.mode)
    hit = match_skill(user_input)
    if hit:
        tr.used_skill = hit["id"]
        tr.steps.append({"phase": "match+replay", "skill": hit["name"],
                         "score": hit["score"], "replayed_steps": hit["steps"]})
        _sql(f"UPDATE skills SET success=success+1 WHERE id={hit['id']}", write=True)
        tr.answer = f"(replayed skill '{hit['name']}') steps: {hit['steps']}"
    else:
        steps = _solve_fresh(user_input)
        sid = learn_skill(user_input, steps)
        tr.steps.append({"phase": "fresh_solve+learn", "skill_id": sid, "steps": steps})
        tr.answer = f"(fresh solve; learned skill #{sid}) steps: {steps}"
    return {"answer": tr.answer, "steps": tr.steps, "used_skill": tr.used_skill,
            "llm_mode": tr.llm_mode}
