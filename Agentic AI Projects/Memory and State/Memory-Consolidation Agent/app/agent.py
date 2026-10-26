"""Memory-Consolidation Agent — research-grade implementation.

A background "sleep" process over a real SQLite episode store:
  cluster -> summarize -> distill to facts -> decay + prune -> write back

Pipeline:
  1. snapshot the store (for rollback)
  2. cluster related episodes by lexical similarity (connected components over a
     Jaccard-overlap graph above a threshold)
  3. summarize each cluster into a compact episode
  4. distill recurring patterns into semantic facts
  5. decay salience over time; prune episodes below a salience floor
  6. recall-regression gate: if post-consolidation recall of probe queries drops
     beyond tolerance, ROLL BACK

Measures the classic consolidation tradeoff: compaction vs recall preservation.
Deterministic + key-independent (clustering/decay are pure functions); the LLM
only improves the cluster summaries.

Ref: Park et al. 2023 (reflection); memory decay / forgetting-curve models.
"""
from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Memory-Consolidation Agent"
AGENT_DESC = "Sleep-time consolidation over real SQLite: cluster, summarize, distill, decay, prune (+rollback)."

_llm = LLMClient()
_DB = "consol.db"
SIM_THRESHOLD = 0.3
SALIENCE_FLOOR = 0.15
HALF_LIFE_DAYS = 14.0
_STOP = {"the", "a", "an", "to", "of", "in", "on", "and", "is", "user"}


def _sql(q, write=False):
    return T.sqlite_query(q, db=_DB, allow_write=write)


def _rows(q):
    try:
        return json.loads(_sql(q)).get("rows", [])
    except Exception:
        return []


def _ensure():
    _sql("CREATE TABLE IF NOT EXISTS cepisodes("
         "id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, summary TEXT, salience REAL)", write=True)
    _sql("CREATE TABLE IF NOT EXISTS cfacts("
         "id INTEGER PRIMARY KEY AUTOINCREMENT, fact TEXT)", write=True)


def _toks(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in _STOP and len(w) > 2}


def _jacc(a, b):
    ta, tb = _toks(a), _toks(b)
    return len(ta & tb) / len(ta | tb) if (ta and tb) else 0.0


def _clusters(episodes):
    """Connected components over the similarity graph."""
    n = len(episodes)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    for i in range(n):
        for j in range(i + 1, n):
            if _jacc(episodes[i][1], episodes[j][1]) >= SIM_THRESHOLD:
                union(i, j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _recall_count(probes) -> int:
    """How many probe keywords still find a matching episode (recall proxy)."""
    eps = _rows("SELECT summary FROM cepisodes")
    hit = 0
    for p in probes:
        if any(p in (s[0] or "").lower() for s in eps):
            hit += 1
    return hit


@dataclass
class Trace:
    task: str
    steps: list = field(default_factory=list)
    answer: str | None = None
    llm_mode: str = "mock"


def consolidate(probes=None) -> dict:
    _ensure()
    probes = probes or []
    before = _rows("SELECT id,summary,salience,ts FROM cepisodes")
    n_before = len(before)
    recall_before = _recall_count(probes)
    snapshot = [(r[1], r[2], r[3]) for r in before]   # for rollback

    if n_before == 0:
        return {"compacted": 0, "n_before": 0, "n_after": 0, "facts": 0,
                "recall_before": 0, "recall_after": 0, "rolled_back": False}

    eps = [(r[0], r[1], r[2], r[3]) for r in before]
    clusters = _clusters([(e[0], e[1]) for e in eps])

    now = time.time()
    new_eps, new_facts = [], []
    for grp in clusters:
        members = [eps[i] for i in grp]
        texts = [m[1] for m in members]
        if len(members) > 1:
            res = _llm.complete("Summarize these related memories into one line.",
                                " | ".join(texts))
            summ = (" / ".join(dict.fromkeys(texts))[:200] if res.mock
                    else res.text.strip()[:200])
            new_facts.append(f"recurring: {texts[0][:60]}")
        else:
            summ = texts[0]
        # salience = max of members, decayed by age
        sal = max(m[2] for m in members)
        age_days = (now - max(m[3] for m in members)) / 86400.0
        sal *= math.exp(-math.log(2) * age_days / HALF_LIFE_DAYS)
        if sal >= SALIENCE_FLOOR:
            new_eps.append((summ, round(sal, 3)))

    # write back: clear + reinsert consolidated set
    _sql("DELETE FROM cepisodes WHERE id >= 0", write=True)
    for summ, sal in new_eps:
        _sql(f"INSERT INTO cepisodes(ts,summary,salience) "
             f"VALUES ({now},'{summ.replace(chr(39),chr(39)*2)}',{sal})", write=True)
    for f in new_facts:
        _sql(f"INSERT INTO cfacts(fact) VALUES ('{f.replace(chr(39),chr(39)*2)}')", write=True)

    recall_after = _recall_count(probes)
    rolled_back = False
    # recall-regression gate
    if probes and recall_after < recall_before:
        _sql("DELETE FROM cepisodes WHERE id >= 0", write=True)
        for summ, sal, ts in snapshot:
            _sql(f"INSERT INTO cepisodes(ts,summary,salience) "
                 f"VALUES ({ts},'{summ.replace(chr(39),chr(39)*2)}',{sal})", write=True)
        rolled_back = True
        recall_after = _recall_count(probes)

    n_after = len(_rows("SELECT id FROM cepisodes"))
    return {"n_before": n_before, "n_after": n_after,
            "compacted": n_before - n_after, "facts": len(new_facts),
            "recall_before": recall_before, "recall_after": recall_after,
            "rolled_back": rolled_back}


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    # if store is empty, seed a few duplicate-ish episodes so consolidation is visible
    if not _rows("SELECT id FROM cepisodes"):
        now = time.time()
        seed = ["user asked about weather in paris", "user asked about weather in london",
                "user asked about the weather again", "user likes jazz music",
                "user enjoys jazz concerts"]
        for s in seed:
            _sql(f"INSERT INTO cepisodes(ts,summary,salience) VALUES ({now},'{s}',0.6)", write=True)
    report = consolidate(probes=["weather", "jazz"])
    answer = (f"(consolidation) {report['n_before']}->{report['n_after']} episodes "
              f"(compacted {report['compacted']}), {report['facts']} fact(s) distilled, "
              f"recall {report['recall_before']}->{report['recall_after']}, "
              f"rolled_back={report['rolled_back']}")
    return {"answer": answer, "steps": [{"phase": "consolidate", **report}],
            "llm_mode": _llm.mode}
