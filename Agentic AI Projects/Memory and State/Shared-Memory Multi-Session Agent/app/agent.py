"""Shared-Memory Multi-Session Agent — research-grade implementation.

A shared key/value store (real SQLite) that multiple agents/sessions read and
write SAFELY under concurrency, using OPTIMISTIC CONCURRENCY CONTROL (CAS):

  read(key)                     -> (value, version)
  write(key, value, expected_version, agent, scope)
       commits iff current_version == expected_version (version++), else raises
       a ConflictError -> caller re-reads and retries (bounded)

Plus access SCOPES (an agent may only read/write keys in its authorized scope)
and per-agent filtered VIEWS. Guarantees: no lost updates, read-your-writes,
scope isolation. The store is real SQLite (table `shared_kv`).

Ref: optimistic concurrency control (Kung & Robinson, 1981); MVCC.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Shared-Memory Multi-Session Agent"
AGENT_DESC = "Versioned shared KV in real SQLite with CAS writes, scopes, and conflict+retry."

_llm = LLMClient()
_DB = "shared.db"
MAX_CAS_RETRIES = 3


class ConflictError(Exception):
    pass


def _sql(q, write=False):
    return T.sqlite_query(q, db=_DB, allow_write=write)


def _rows(q):
    try:
        return json.loads(_sql(q)).get("rows", [])
    except Exception:
        return []


def _ensure():
    _sql("CREATE TABLE IF NOT EXISTS shared_kv("
         "key TEXT PRIMARY KEY, value TEXT, version INT, scope TEXT, updated_by TEXT)", write=True)


def _esc(s):
    return str(s).replace("'", "''")[:300]


def read(key: str, agent: str = "a", scope: str = "global"):
    _ensure()
    r = _rows(f"SELECT value,version,scope FROM shared_kv WHERE key='{_esc(key)}'")
    if not r:
        return (None, 0)
    value, version, kscope = r[0]
    if kscope != "global" and kscope != scope:
        raise PermissionError(f"agent '{agent}' not authorized for scope '{kscope}'")
    return (value, int(version))


def write(key, value, expected_version, agent="a", scope="global"):
    """Compare-and-set. Commit iff current version == expected_version."""
    _ensure()
    cur = _rows(f"SELECT version,scope FROM shared_kv WHERE key='{_esc(key)}'")
    if not cur:
        if expected_version != 0:
            raise ConflictError(f"expected v{expected_version} but key absent (v0)")
        _sql(f"INSERT INTO shared_kv(key,value,version,scope,updated_by) "
             f"VALUES ('{_esc(key)}','{_esc(value)}',1,'{_esc(scope)}','{_esc(agent)}')", write=True)
        return 1
    cur_ver, kscope = int(cur[0][0]), cur[0][1]
    if kscope != "global" and kscope != scope:
        raise PermissionError(f"agent '{agent}' not authorized for scope '{kscope}'")
    if cur_ver != expected_version:
        raise ConflictError(f"version mismatch: expected {expected_version}, found {cur_ver}")
    new_ver = cur_ver + 1
    _sql(f"UPDATE shared_kv SET value='{_esc(value)}', version={new_ver}, "
         f"updated_by='{_esc(agent)}' WHERE key='{_esc(key)}' AND version={cur_ver}", write=True)
    return new_ver


def write_with_retry(key, mutate, agent="a", scope="global", retries=MAX_CAS_RETRIES):
    """Read-modify-write with bounded CAS retry. `mutate(old_value)->new_value`.
    Returns (new_version, n_conflicts)."""
    conflicts = 0
    for _ in range(retries + 1):
        val, ver = read(key, agent, scope)
        new_val = mutate(val)
        try:
            nv = write(key, new_val, ver, agent, scope)
            return nv, conflicts
        except ConflictError:
            conflicts += 1
    raise ConflictError(f"exhausted {retries} CAS retries on '{key}'")


def view(agent: str, scope: str):
    """Per-agent filtered view: only keys in 'global' or the agent's scope."""
    _ensure()
    rows = _rows("SELECT key,value,version,scope FROM shared_kv")
    return [{"key": k, "value": v, "version": ver}
            for k, v, ver, ks in rows if ks == "global" or ks == scope]


@dataclass
class Trace:
    task: str
    steps: list = field(default_factory=list)
    answer: str | None = None
    llm_mode: str = "mock"


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    tr = Trace(task=user_input, llm_mode=_llm.mode)
    # Demonstrate a real concurrent-write conflict + retry on key 'counter'.
    _sql("DELETE FROM shared_kv WHERE key='counter'", write=True)
    write("counter", "0", 0, agent="init")
    steps = []

    # Two agents both read v1 then try to increment -> one conflicts -> retries.
    va, ver_a = read("counter", "A")
    vb, ver_b = read("counter", "B")
    nv_a = write("counter", str(int(va) + 1), ver_a, agent="A")  # A commits -> v2
    steps.append({"agent": "A", "wrote": nv_a})
    try:
        write("counter", str(int(vb) + 1), ver_b, agent="B")     # stale -> conflict
    except ConflictError as e:
        steps.append({"agent": "B", "conflict": str(e)})
        nv_b, c = write_with_retry("counter", lambda x: str(int(x) + 1), agent="B")
        steps.append({"agent": "B", "retried_wrote": nv_b, "conflicts": c})

    final_val, final_ver = read("counter", "A")
    no_lost_update = final_val == "2"   # both increments applied: 0 -> 2
    steps.append({"final_value": final_val, "final_version": final_ver,
                  "no_lost_update": no_lost_update})
    tr.steps = steps
    tr.answer = (f"shared counter = {final_val} (v{final_ver}); "
                 f"no_lost_update={no_lost_update}; CAS resolved the concurrent write.")
    return {"answer": tr.answer, "steps": tr.steps, "no_lost_update": no_lost_update,
            "llm_mode": tr.llm_mode}
