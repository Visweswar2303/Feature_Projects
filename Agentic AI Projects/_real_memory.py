"""Real agent cores for the Memory and State category.

Each body is a genuine implementation: real persistence via the sandbox SQLite
(T.sqlite_query, file-backed) plus _llm.complete for extraction/summarization/
recall reasoning. Works in mock mode (deterministic _llm text, real SQLite),
and does real OpenAI reasoning when OPENAI_API_KEY is set.

Note: the sandbox DB is shared, so every body uses its own distinct table name.
"""
from __future__ import annotations


def register(BODIES: dict, AGENT_HEADER: str) -> None:

    # -- Episodic-Memory ----------------------------------------------------
    BODIES["Memory and State/Episodic-Memory Agent"] = AGENT_HEADER + '''
import re, json

AGENT_NAME = "Episodic-Memory Agent"
AGENT_DESC = "Stores each interaction as a timestamped episode in SQLite; recalls by keyword+recency."

_TABLE = "episodes"

def _ensure():
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {_TABLE} (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, text TEXT)", allow_write=True)

def _recall(query, limit=5):
    rows = []
    kws = [w for w in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(w) > 2][:4]
    seen = set()
    for kw in kws:
        safe = kw.replace("'", "")
        r = T.sqlite_query(f"SELECT id, ts, text FROM {_TABLE} WHERE lower(text) LIKE '%{safe}%' ORDER BY ts DESC LIMIT {limit}")
        try:
            for row in json.loads(r).get("rows", []):
                if row[0] not in seen:
                    seen.add(row[0]); rows.append(row)
        except Exception:
            pass
    if not rows:
        r = T.sqlite_query(f"SELECT id, ts, text FROM {_TABLE} ORDER BY ts DESC LIMIT {limit}")
        try:
            rows = json.loads(r).get("rows", [])
        except Exception:
            rows = []
    return rows[:limit]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    steps = []
    recalled = _recall(user_input)
    steps.append({"recalled_episodes": [r[2] for r in recalled]})
    context = "\\n".join(f"- {r[2]}" for r in recalled) or "(no prior episodes)"
    res = _llm.complete(
        "You are an assistant with episodic memory. Use recalled past episodes as context.",
        f"Recalled episodes:\\n{context}\\n\\nCurrent request: {user_input}")
    safe = user_input.replace("'", "''")
    T.sqlite_query(f"INSERT INTO {_TABLE} (ts, text) VALUES ({time.time()}, '{safe}')", allow_write=True)
    steps.append({"stored_episode": user_input})
    return {"answer": res.text, "steps": steps, "llm_mode": _llm.mode}
'''

    # -- Semantic-Memory ----------------------------------------------------
    BODIES["Memory and State/Semantic-Memory Agent"] = AGENT_HEADER + '''
import re, json

AGENT_NAME = "Semantic-Memory Agent"
AGENT_DESC = "Extracts (subject,predicate,object) facts, stores in SQLite, resolves conflicts, recalls."

_TABLE = "facts"

def _ensure():
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {_TABLE} (id INTEGER PRIMARY KEY AUTOINCREMENT, subj TEXT, pred TEXT, obj TEXT, active INTEGER DEFAULT 1, ts REAL)", allow_write=True)

def _extract(text):
    res = _llm.complete(
        "Extract atomic facts as JSON list of [subject,predicate,object] triples. Output ONLY JSON.",
        text)
    try:
        data = json.loads(re.search(r"\\[.*\\]", res.text, re.S).group(0))
        return [(str(a), str(b), str(c)) for a, b, c in data][:10]
    except Exception:
        # mock/fallback: store the whole input as one opaque fact
        return [("user", "stated", text.strip()[:120])]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    steps = []
    facts = _extract(user_input)
    for subj, pred, obj in facts:
        s, p, o = (x.replace("'", "''") for x in (subj, pred, obj))
        # conflict: supersede older fact with same subject+predicate
        T.sqlite_query(f"UPDATE {_TABLE} SET active=0 WHERE subj='{s}' AND pred='{p}' AND active=1", allow_write=True)
        T.sqlite_query(f"INSERT INTO {_TABLE} (subj,pred,obj,active,ts) VALUES ('{s}','{p}','{o}',1,{time.time()})", allow_write=True)
    steps.append({"stored_facts": facts})
    r = T.sqlite_query(f"SELECT subj,pred,obj FROM {_TABLE} WHERE active=1 ORDER BY ts DESC LIMIT 20")
    try:
        active = json.loads(r).get("rows", [])
    except Exception:
        active = []
    steps.append({"active_facts": active})
    res = _llm.complete(
        "Answer using the known facts (semantic memory).",
        f"Known facts: {active}\\n\\nRequest: {user_input}")
    return {"answer": res.text, "steps": steps, "llm_mode": _llm.mode}
'''

    # -- Procedural-Memory --------------------------------------------------
    BODIES["Memory and State/Procedural-Memory Agent"] = AGENT_HEADER + '''
import re, json

AGENT_NAME = "Procedural-Memory Agent"
AGENT_DESC = "Learns reusable skills (procedures) in SQLite and replays them on matching requests."

_TABLE = "skills"

def _ensure():
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {_TABLE} (id INTEGER PRIMARY KEY AUTOINCREMENT, sig TEXT, steps TEXT, uses INTEGER DEFAULT 0)", allow_write=True)

def _sig(text):
    words = [w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3]
    return " ".join(sorted(set(words))[:5])

def _match(sig):
    for token in sig.split():
        r = T.sqlite_query(f"SELECT id, sig, steps, uses FROM {_TABLE} WHERE sig LIKE '%{token}%' LIMIT 1")
        try:
            rows = json.loads(r).get("rows", [])
            if rows:
                return rows[0]
        except Exception:
            pass
    return None

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    steps = []
    sig = _sig(user_input)
    hit = _match(sig)
    if hit:
        steps.append({"matched_skill": hit[1], "action": "replay"})
        T.sqlite_query(f"UPDATE {_TABLE} SET uses=uses+1 WHERE id={hit[0]}", allow_write=True)
        res = _llm.complete("Replay this known procedure to solve the request.",
                            f"Procedure steps: {hit[2]}\\nRequest: {user_input}")
    else:
        steps.append({"matched_skill": None, "action": "solve-fresh-and-learn"})
        res = _llm.complete("Solve the request and describe the reusable steps you took.", user_input)
        st = res.text.replace("'", "''")[:1000]
        sg = sig.replace("'", "''")
        T.sqlite_query(f"INSERT INTO {_TABLE} (sig, steps, uses) VALUES ('{sg}','{st}',1)", allow_write=True)
        steps.append({"learned_skill_sig": sig})
    return {"answer": res.text, "steps": steps, "llm_mode": _llm.mode}
'''

    # -- Working-Memory & Context Manager -----------------------------------
    BODIES["Memory and State/Working-Memory and Context Manager"] = AGENT_HEADER + '''
import re

AGENT_NAME = "Working-Memory & Context Manager"
AGENT_DESC = "Packs context under a token budget with pinning and LLM summarization of overflow."

_BUDGET_TOKENS = 120  # small budget to force compaction in the demo

def _toks(s):
    return len(s.split())

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps = []
    # Split input into segments; first segment is pinned (the task/goal).
    segs = [s.strip() for s in re.split(r"(?<=[.!?])\\s+|\\n+", user_input) if s.strip()]
    if not segs:
        segs = [user_input]
    pinned = segs[0]
    rest = segs[1:]
    used = _toks(pinned)
    kept, overflow = [pinned], []
    for seg in rest:
        if used + _toks(seg) <= _BUDGET_TOKENS:
            kept.append(seg); used += _toks(seg)
        else:
            overflow.append(seg)
    steps.append({"pinned": pinned, "kept_segments": len(kept), "overflow_segments": len(overflow), "budget_tokens": _BUDGET_TOKENS})
    summary = ""
    if overflow:
        res = _llm.complete("Summarize the following overflow context in 1-2 sentences, preserving load-bearing facts.",
                            "\\n".join(overflow))
        summary = res.text
        steps.append({"compressed_overflow_to": summary[:200]})
    assembled = "\\n".join(kept) + (f"\\n[summary of older context]: {summary}" if summary else "")
    res = _llm.complete("Answer using the assembled working-memory context (pinned goal must be honored).",
                        f"Working memory:\\n{assembled}\\n\\nRespond to the pinned goal.")
    return {"answer": res.text, "steps": steps, "llm_mode": _llm.mode}
'''

    # -- Memory-Consolidation ----------------------------------------------
    BODIES["Memory and State/Memory-Consolidation Agent"] = AGENT_HEADER + '''
import re, json

AGENT_NAME = "Memory-Consolidation Agent"
AGENT_DESC = "Reads stored episodes, distills them into facts via the LLM, prunes, writes back."

_EP = "consol_episodes"
_FACTS = "consol_facts"

def _ensure():
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {_EP} (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT)", allow_write=True)
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {_FACTS} (id INTEGER PRIMARY KEY AUTOINCREMENT, fact TEXT)", allow_write=True)

def _count(table):
    r = T.sqlite_query(f"SELECT COUNT(*) FROM {table}")
    try:
        return json.loads(r)["rows"][0][0]
    except Exception:
        return 0

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    steps = []
    # Seed: treat the input as a new episode to add to the pool first.
    safe = user_input.replace("'", "''")
    T.sqlite_query(f"INSERT INTO {_EP} (text) VALUES ('{safe}')", allow_write=True)
    before = _count(_EP)
    r = T.sqlite_query(f"SELECT text FROM {_EP} ORDER BY id DESC LIMIT 20")
    try:
        episodes = [row[0] for row in json.loads(r).get("rows", [])]
    except Exception:
        episodes = []
    steps.append({"episodes_before": before})
    res = _llm.complete(
        "Consolidate these episodes: cluster related ones and distill durable facts. "
        "Output a short bullet list of distilled facts.",
        "\\n".join(f"- {e}" for e in episodes))
    distilled = res.text
    for line in [l.strip("-* ").strip() for l in distilled.splitlines() if l.strip()][:10]:
        T.sqlite_query(f"INSERT INTO {_FACTS} (fact) VALUES ('{line.replace(chr(39),chr(39)*2)}')", allow_write=True)
    # prune: keep only the most recent 10 episodes
    T.sqlite_query(f"DELETE FROM {_EP} WHERE id NOT IN (SELECT id FROM {_EP} ORDER BY id DESC LIMIT 10)", allow_write=True)
    steps.append({"episodes_after": _count(_EP), "facts_total": _count(_FACTS)})
    return {"answer": f"Consolidated {before} episodes into distilled facts.\\n{distilled}",
            "steps": steps, "llm_mode": _llm.mode}
'''

    # -- Shared-Memory Multi-Session ---------------------------------------
    BODIES["Memory and State/Shared-Memory Multi-Session Agent"] = AGENT_HEADER + '''
import json

AGENT_NAME = "Shared-Memory Multi-Session Agent"
AGENT_DESC = "Versioned SQLite store with compare-and-set writes; demonstrates a concurrent-write conflict + retry."

_TABLE = "shared_kv"

def _ensure():
    T.sqlite_query(f"CREATE TABLE IF NOT EXISTS {_TABLE} (k TEXT PRIMARY KEY, v TEXT, version INTEGER)", allow_write=True)

def _read(key):
    r = T.sqlite_query(f"SELECT v, version FROM {_TABLE} WHERE k='{key}'")
    try:
        rows = json.loads(r).get("rows", [])
        return (rows[0][0], rows[0][1]) if rows else (None, 0)
    except Exception:
        return (None, 0)

def _cas(key, new_val, expected_version):
    cur_val, cur_ver = _read(key)
    if cur_ver != expected_version:
        return False, cur_ver
    v = new_val.replace("'", "''")
    if cur_val is None:
        T.sqlite_query(f"INSERT INTO {_TABLE} (k,v,version) VALUES ('{key}','{v}',{expected_version+1})", allow_write=True)
    else:
        T.sqlite_query(f"UPDATE {_TABLE} SET v='{v}', version={expected_version+1} WHERE k='{key}'", allow_write=True)
    return True, expected_version + 1

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    steps = []
    key = "note"
    # Agent A and Agent B both read the same version, then both try to write (conflict).
    _, ver = _read(key)
    steps.append({"both_agents_read_version": ver})
    okA, vA = _cas(key, f"A: {user_input[:40]}", ver)
    steps.append({"agentA_write": "committed" if okA else "conflict", "version": vA})
    okB, vB = _cas(key, f"B: {user_input[:40]}", ver)  # stale version -> conflict
    if not okB:
        steps.append({"agentB_write": "conflict-detected", "retrying_at_version": vB})
        _, fresh = _read(key)
        okB, vB = _cas(key, f"B(retry): {user_input[:40]}", fresh)
        steps.append({"agentB_retry": "committed" if okB else "failed", "version": vB})
    final_val, final_ver = _read(key)
    res = _llm.complete("Summarize the outcome of two agents writing to shared memory with CAS.",
                        f"Final value: {final_val} at version {final_ver}. Steps: {steps}")
    return {"answer": res.text, "steps": steps, "llm_mode": _llm.mode}
'''
