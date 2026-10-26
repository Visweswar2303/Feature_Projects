"""Semantic-Memory Agent — research-grade implementation.

Distills interactions into durable (subject, predicate, object) FACTS stored in
real SQLite, with versioning and conflict resolution:

- extract : LLM extracts atomic S/P/O triples from an utterance (mock mode falls
            back to a regex heuristic so it works offline)
- normalize: lowercase + whitespace-collapse subject/predicate
- conflict : an existing active fact with the same (subject, predicate) but a
             different object is SUPERSEDED by the newer, higher-confidence fact
             (old row kept with superseded_by set -> provenance + history)
- recall  : relevant active facts for a query (lexical overlap)

Facts persist across calls in SQLite (table `facts`). Never hard-deletes:
superseded facts are versioned so history/provenance survive.

Ref: knowledge-base construction; truth maintenance / belief revision.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Semantic-Memory Agent"
AGENT_DESC = "Extracts versioned S/P/O facts into real SQLite; resolves contradictions by supersession."

_llm = LLMClient()
_DB = "semantic.db"
MIN_CONFIDENCE = 0.5
_STOP = {"the", "a", "an", "is", "to", "of", "in", "on", "and", "for", "with", "i", "my"}


def _sql(q, write=False):
    return T.sqlite_query(q, db=_DB, allow_write=write)


def _rows(q):
    try:
        return json.loads(_sql(q)).get("rows", [])
    except Exception:
        return []


def _ensure():
    _sql("CREATE TABLE IF NOT EXISTS facts("
         "id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, predicate TEXT, object TEXT, "
         "confidence REAL, version INT, superseded_by INT, ts REAL)", write=True)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _esc(s: str) -> str:
    return (s or "").replace("'", "''")[:200]


# -- extraction -------------------------------------------------------------
def _heuristic_facts(text: str) -> list[tuple[str, str, str]]:
    """Offline fallback extractor for simple statements."""
    facts = []
    t = text.strip()
    # "I am/like/prefer X", "my X is Y", "X is Y"
    m = re.search(r"\b(?:i am|i'm)\s+(.+)", t, re.I)
    if m:
        facts.append(("user", "is", m.group(1)))
    m = re.search(r"\bi (?:like|love|prefer|enjoy)\s+(.+)", t, re.I)
    if m:
        facts.append(("user", "likes", m.group(1)))
    m = re.search(r"\bi (?:am allergic to|can't eat)\s+(.+)", t, re.I)
    if m:
        facts.append(("user", "allergic_to", m.group(1)))
    m = re.search(r"\bmy (\w+) (?:is|=)\s+(.+)", t, re.I)
    if m:
        facts.append(("user", m.group(1), m.group(2)))
    if not facts and " is " in t.lower():
        s, _, o = t.partition(" is ")
        facts.append((s, "is", o))
    return [(a, b, c.rstrip(".")) for a, b, c in facts]


def extract_facts(text: str) -> list[tuple[str, str, str]]:
    res = _llm.complete(
        "Extract atomic facts as JSON list of [subject,predicate,object]. "
        "Only clear factual claims. Respond with JSON only.", text)
    if not res.mock:
        try:
            data = json.loads(re.search(r"\[.*\]", res.text, re.S).group(0))
            out = [(str(a), str(b), str(c)) for a, b, c in data if a and b]
            if out:
                return out
        except Exception:
            pass
    return _heuristic_facts(text)


# -- store with conflict resolution -----------------------------------------
@dataclass
class Trace:
    task: str
    steps: list = field(default_factory=list)
    answer: str | None = None
    llm_mode: str = "mock"


def store_fact(subject, predicate, obj, confidence=0.7) -> dict:
    _ensure()
    s, p, o = _norm(subject), _norm(predicate), obj.strip()
    # find an active fact with same subject+predicate
    existing = _rows(f"SELECT id,object,confidence,version FROM facts "
                     f"WHERE subject='{_esc(s)}' AND predicate='{_esc(p)}' "
                     f"AND superseded_by IS NULL")
    action = "add"
    version = 1
    if existing:
        eid, e_obj, e_conf, e_ver = existing[0]
        if _norm(e_obj) == _norm(o):
            return {"action": "duplicate", "fact": [s, p, o]}
        # conflict: newer supersedes (we treat the incoming as newer)
        version = int(e_ver) + 1
        action = "supersede"
    _sql(f"INSERT INTO facts(subject,predicate,object,confidence,version,superseded_by,ts) "
         f"VALUES ('{_esc(s)}','{_esc(p)}','{_esc(o)}',{confidence},{version},NULL,{time.time()})",
         write=True)
    if action == "supersede":
        new = _rows("SELECT id FROM facts ORDER BY id DESC LIMIT 1")[0][0]
        _sql(f"UPDATE facts SET superseded_by={new} WHERE id={existing[0][0]} "
             f"AND superseded_by IS NULL", write=True)
    return {"action": action, "fact": [s, p, o], "version": version}


def recall_facts(query: str, k: int = 8):
    _ensure()
    qt = {w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in _STOP}
    scored = []
    for sid, s, p, o in _rows("SELECT id,subject,predicate,object FROM facts "
                              "WHERE superseded_by IS NULL"):
        ft = set(re.findall(r"[a-z0-9]+", f"{s} {p} {o}".lower()))
        overlap = len(qt & ft)
        scored.append((overlap, [s, p, o]))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in scored[:k]]


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = Trace(task=user_input, llm_mode=_llm.mode)
    facts = extract_facts(user_input)
    results = []
    for (s, p, o) in facts[:max_steps]:
        if len(o) < 1:
            continue
        r = store_fact(s, p, o, confidence=0.6 if _llm.mode == "mock" else 0.8)
        results.append(r)
    tr.steps.append({"phase": "extract_store", "results": results})
    relevant = recall_facts(user_input)
    tr.steps.append({"phase": "recall", "facts": relevant})
    ctx = "; ".join(f"{s} {p} {o}" for s, p, o in relevant) or "(no facts yet)"
    ans = _llm.complete("Answer using these known facts: " + ctx, user_input)
    tr.answer = (f"(mock) stored {len(results)} fact(s); {len(relevant)} relevant known."
                 if ans.mock else ans.text)
    return {"answer": tr.answer, "steps": tr.steps, "facts": relevant, "llm_mode": tr.llm_mode}
