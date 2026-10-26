"""Four memory strategies (README §4): buffer, summary, entity, vector. Each builds the
context string injected into the next turn; vector memory retrieves relevant past turns."""
from __future__ import annotations
import re
import numpy as np

from .config import settings
from .embedding import embed, tokenize


class Session:
    def __init__(self):
        self.turns: list[dict] = []           # {role, content}
        self.summary: str = ""
        self.entities: dict[str, str] = {}
        self.vectors: list[tuple[np.ndarray, str]] = []   # (vec, "role: content")


def _tok_count(s: str) -> int:
    return len(tokenize(s))


def buffer_context(sess: Session) -> str:
    turns = sess.turns[-settings.buffer_turns * 2:]
    return "\n".join(f"{t['role']}: {t['content']}" for t in turns)


def summary_context(sess: Session) -> str:
    return sess.summary or "(no summary yet)"


def entity_context(sess: Session) -> str:
    if not sess.entities:
        return "(no entities tracked)"
    return "; ".join(f"{k}={v}" for k, v in sess.entities.items())


def vector_context(sess: Session, query: str, k: int = 3) -> str:
    if not sess.vectors:
        return "(no memory)"
    qv = embed(query)
    scored = sorted(sess.vectors, key=lambda vt: float(vt[0] @ qv), reverse=True)
    return "\n".join(text for _, text in scored[:k])


def build_context(sess: Session, mode: str, query: str) -> str:
    return {
        "buffer": lambda: buffer_context(sess),
        "summary": lambda: summary_context(sess),
        "entity": lambda: entity_context(sess),
        "vector": lambda: vector_context(sess, query),
    }.get(mode, lambda: buffer_context(sess))()


# ---- updates after each turn ----
# "my X is Y" — stop Y at a conjunction, comma, or sentence end (non-greedy, bounded)
_ENTITY_PAT = re.compile(r"\bmy (\w+) is ([\w@.\-]+(?:\s+[\w@.\-]+){0,3}?)(?=\s+and\b|\s+but\b|[,.]|$)", re.I)


def update_memory(sess: Session, user_msg: str, bot_msg: str, mode: str) -> None:
    sess.turns.append({"role": "user", "content": user_msg})
    sess.turns.append({"role": "assistant", "content": bot_msg})
    # entity extraction (simple "my X is Y")
    for m in _ENTITY_PAT.finditer(user_msg):
        sess.entities[m.group(1).lower()] = m.group(2).strip()
    # vector memory
    sess.vectors.append((embed(user_msg), f"user: {user_msg}"))
    # running summary (truncate to token cap)
    sess.summary = (sess.summary + " " + user_msg).strip()
    toks = sess.summary.split()
    if len(toks) > settings.memory_token_cap:
        sess.summary = " ".join(toks[-settings.memory_token_cap:])
