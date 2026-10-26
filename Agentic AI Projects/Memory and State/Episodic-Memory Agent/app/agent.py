"""Episodic-Memory Agent — research-grade implementation.

Stores specific timestamped events ("episodes") in a real SQLite store and
recalls the relevant ones for a new turn using a blended score:

    score(e, q) = w_r * relevance(e, q) + w_t * recency(e) + w_s * salience(e)

- relevance : lexical overlap (Jaccard over content tokens) with the query
- recency   : exponential decay exp(-ln2 * age_days / half_life_days)
- salience  : importance weight assigned at encode time (default 0.5)

Recall returns the top-k episodes which are injected into the answer context.
Episodes persist across calls in SQLite (table `episodes`).

Offline (mock) mode is deterministic; the SQLite store is real either way.
Real LLM (OPENAI_API_KEY) is used only for encoding a concise episode summary
and composing the final answer.

Ref: Park et al. 2023 "Generative Agents" (memory stream: relevance+recency+
importance); Packer et al. 2023 "MemGPT".
"""
from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Episodic-Memory Agent"
AGENT_DESC = "Stores timestamped episodes in real SQLite; recalls by relevance x recency x salience."

_llm = LLMClient()

# recall weights + recency half-life (days)
W_REL, W_REC, W_SAL = 0.6, 0.2, 0.2
HALF_LIFE_DAYS = 30.0
RECALL_K = 5
_DB = "episodic.db"
_STOP = {"the", "a", "an", "is", "to", "of", "in", "on", "and", "i", "my", "me",
         "it", "for", "with", "what", "that", "this", "do", "you", "was"}


def _sql(q: str, write: bool = False):
    return T.sqlite_query(q, db=_DB, allow_write=write)


def _ensure():
    _sql("CREATE TABLE IF NOT EXISTS episodes("
         "id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, actors TEXT, "
         "summary TEXT, salience REAL, pii INTEGER)", write=True)


def _rows(q: str):
    raw = _sql(q)
    try:
        return json.loads(raw).get("rows", [])
    except Exception:
        return []


def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if t not in _STOP and len(t) > 1}


def _relevance(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _recency(ts: float, now: float) -> float:
    age_days = max(0.0, (now - ts) / 86400.0)
    return math.exp(-math.log(2) * age_days / HALF_LIFE_DAYS)


def _is_pii(text: str) -> bool:
    return bool(re.search(r"\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b|@\w+\.\w+", text or ""))


@dataclass
class Episode:
    id: int
    ts: float
    summary: str
    salience: float
    score: float = 0.0


@dataclass
class Trace:
    task: str
    steps: list = field(default_factory=list)
    answer: str | None = None
    recalled: list = field(default_factory=list)
    llm_mode: str = "mock"


def encode_episode(interaction: str, salience: float = 0.5) -> int:
    """Summarize + store an interaction as an episode. Returns row id."""
    _ensure()
    res = _llm.complete(
        "Summarize this interaction as one concise episodic memory line.",
        interaction)
    summary = interaction.strip() if res.mock else (res.text.strip() or interaction.strip())
    summary = summary.replace("'", "''")[:400]
    pii = 1 if _is_pii(interaction) else 0
    _sql(f"INSERT INTO episodes(ts,actors,summary,salience,pii) "
         f"VALUES ({time.time()}, 'user,agent', '{summary}', {salience}, {pii})", write=True)
    r = _rows("SELECT id FROM episodes ORDER BY id DESC LIMIT 1")
    return r[0][0] if r else -1


def recall(query: str, k: int = RECALL_K) -> list[Episode]:
    _ensure()
    now = time.time()
    out = []
    for rid, ts, summary, sal in _rows("SELECT id,ts,summary,salience FROM episodes"):
        score = (W_REL * _relevance(summary, query)
                 + W_REC * _recency(ts, now)
                 + W_SAL * float(sal))
        out.append(Episode(id=rid, ts=ts, summary=summary, salience=float(sal), score=score))
    out.sort(key=lambda e: e.score, reverse=True)
    return out[:k]


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = Trace(task=user_input, llm_mode=_llm.mode)
    # recall relevant episodes BEFORE storing the new one
    recalled = recall(user_input)
    tr.recalled = [asdict(e) for e in recalled]
    tr.steps.append({"phase": "recall", "k": len(recalled),
                     "top": [{"summary": e.summary, "score": round(e.score, 3)} for e in recalled]})

    # compose an answer grounded in recalled memory
    ctx = "\n".join(f"- {e.summary} (score={e.score:.2f})" for e in recalled) or "(no prior episodes)"
    ans = _llm.complete(
        "You are an assistant with episodic memory. Use the recalled episodes to inform your reply.",
        f"Recalled episodes:\n{ctx}\n\nUser: {user_input}")
    answer = (f"(mock) noted. recalled {len(recalled)} episode(s)."
              if ans.mock else ans.text)

    # store this interaction as a new episode (higher salience if it says 'remember')
    sal = 0.8 if re.search(r"\bremember|prefer|always|never\b", user_input.lower()) else 0.5
    eid = encode_episode(user_input, salience=sal)
    tr.steps.append({"phase": "encode", "episode_id": eid, "salience": sal})
    tr.answer = answer
    return {"answer": tr.answer, "steps": tr.steps, "recalled": tr.recalled,
            "llm_mode": tr.llm_mode}
