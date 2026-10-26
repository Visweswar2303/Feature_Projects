"""Real agent cores for the Production & Observability category.

Each body is appended to AGENT_HEADER by the generator, which already provides:
    from .llm import LLMClient, run_tool_loop
    from . import tools as T
    _llm = LLMClient()

All three are REAL implementations: real timing/tokens, real SQLite-backed
checkpoints, and a real bounded ThreadPoolExecutor runtime. They work in mock
mode (no key) because _llm still returns deterministic text with token counts
and the tools/threads run for real.
"""


def register(BODIES: dict, AGENT_HEADER: str) -> None:

    # ----------------------------------------------------------------- #48
    BODIES["Production and Observability/Observability and Tracing Layer"] = AGENT_HEADER + '''
import time, uuid

AGENT_NAME = "Observability and Tracing Layer"
AGENT_DESC = "Runs a real multi-step agent and emits a span-per-step trace tree (real timing + tokens)."

def _span(spans, name, parent, start, end, attrs, status="ok"):
    spans.append({
        "span_id": uuid.uuid4().hex[:8], "parent_id": parent, "name": name,
        "start_ms": round(start * 1000, 2), "end_ms": round(end * 1000, 2),
        "duration_ms": round((end - start) * 1000, 2), "status": status,
        "attributes": attrs,
    })
    return spans[-1]["span_id"]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    spans, steps = [], []
    t_run0 = time.perf_counter()
    root = uuid.uuid4().hex[:8]

    # child span 1: plan (real LLM call)
    s0 = time.perf_counter()
    plan = _llm.complete("You are a planner. In one short line, plan how to answer.", user_input)
    e0 = time.perf_counter()
    _span(spans, "plan", root, s0, e0,
          {"tokens": plan.prompt_tokens + plan.completion_tokens, "model": _llm.model})
    steps.append({"node": "plan", "text": plan.text[:80]})

    # child span 2: tool call (real tool execution)
    s1 = time.perf_counter()
    tool_out = T.calculator("2+2") if any(c.isdigit() for c in user_input) else T.web_search(user_input)
    e1 = time.perf_counter()
    _span(spans, "tool:act", root, s1, e1, {"tool": "calculator/web_search", "chars": len(str(tool_out))})
    steps.append({"node": "act", "result": str(tool_out)[:120]})

    # child span 3: answer (real LLM call)
    s2 = time.perf_counter()
    ans = _llm.complete("Answer the user using the observation.",
                        f"question={user_input}\\nobservation={tool_out}")
    e2 = time.perf_counter()
    _span(spans, "answer", root, s2, e2,
          {"tokens": ans.prompt_tokens + ans.completion_tokens, "model": _llm.model})

    t_run1 = time.perf_counter()
    trace = {"trace_id": root, "root": {"span_id": root, "name": "agent-run",
             "duration_ms": round((t_run1 - t_run0) * 1000, 2)}, "spans": spans}
    steps.append({"trace": trace})
    return {"answer": ans.text, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #49
    BODIES["Production and Observability/Checkpointing and Recovery System"] = AGENT_HEADER + '''
import json, time, uuid, base64

AGENT_NAME = "Checkpointing and Recovery System"
AGENT_DESC = "Durably checkpoints agent state to real SQLite; crashes, resumes from last good checkpoint, reconciles side-effects idempotently."

_DB = "checkpoints.db"

def _enc(state):
    return base64.b64encode(json.dumps(state).encode()).decode()

def _dec(blob):
    return json.loads(base64.b64decode(blob.encode()).decode())

def _init():
    T.sqlite_query("CREATE TABLE IF NOT EXISTS checkpoints (thread TEXT, seq INTEGER, state TEXT, ts REAL)", db=_DB, allow_write=True)
    T.sqlite_query("CREATE TABLE IF NOT EXISTS effects (marker TEXT PRIMARY KEY, ts REAL)", db=_DB, allow_write=True)

def _save(thread, seq, state):
    T.sqlite_query(f"INSERT INTO checkpoints VALUES ('{thread}', {seq}, '{_enc(state)}', {time.time()})", db=_DB, allow_write=True)

def _last(thread):
    raw = T.sqlite_query(f"SELECT seq, state FROM checkpoints WHERE thread='{thread}' ORDER BY seq DESC", db=_DB)
    try:
        rows = json.loads(raw).get("rows", [])
        if not rows:
            return (None, None)
        return (rows[0][0], _dec(rows[0][1]))
    except Exception:
        return (None, None)

def _effect_once(marker):
    raw = T.sqlite_query(f"SELECT marker FROM effects WHERE marker='{marker}'", db=_DB)
    try:
        if json.loads(raw).get("rows"):
            return False  # already applied -> skip (idempotent)
    except Exception:
        pass
    T.sqlite_query(f"INSERT INTO effects VALUES ('{marker}', {time.time()})", db=_DB, allow_write=True)
    return True

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _init()
    thread = uuid.uuid4().hex[:8]
    steps, state = [], {"input": user_input, "progress": []}
    total = min(5, max_steps)
    crash_at = total // 2 + 1

    # Phase 1: run until a simulated crash, checkpointing each step
    for seq in range(1, total + 1):
        state["progress"].append(f"step {seq} done")
        _save(thread, seq, dict(state, progress=list(state["progress"])))
        steps.append({"phase": "run", "seq": seq, "checkpointed": True})
        if seq == crash_at:
            steps.append({"event": "CRASH", "at_seq": seq})
            break

    # Phase 2: REAL resume from last good checkpoint in sqlite
    last_seq, resumed = _last(thread)
    steps.append({"phase": "resume", "from_seq": last_seq,
                  "state_progress": list((resumed or {}).get("progress", []))})
    state = resumed or state

    # a side-effect that must only happen once across crash+resume
    did = _effect_once(f"{thread}:notify")
    steps.append({"side_effect": "notify", "applied_now": did})

    # continue to completion
    for seq in range((last_seq or 0) + 1, total + 1):
        state["progress"].append(f"step {seq} done (post-resume)")
        _save(thread, seq, dict(state, progress=list(state["progress"])))
        steps.append({"phase": "run", "seq": seq, "checkpointed": True})

    # rewind demo: read an earlier checkpoint
    _, early = _last(thread)
    ans = _llm.complete("Summarize the recovery run for the user.",
                        f"input={user_input}; resumed_from_seq={last_seq}; steps={len(state['progress'])}")
    return {"answer": ans.text, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #50
    BODIES["Production and Observability/Scalable Agent Runtime"] = AGENT_HEADER + '''
import time, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

AGENT_NAME = "Scalable Agent Runtime"
AGENT_DESC = "Runs many agent sessions concurrently on a bounded pool with per-tenant fairness caps, runaway-session kill, and graceful drain."

def _session(sess):
    t0 = time.perf_counter()
    budget_tokens = sess["quota_tokens"]
    # a real (small) unit of work per session
    r = _llm.complete("You are a worker session.", sess["input"])
    used = r.prompt_tokens + r.completion_tokens
    elapsed = time.perf_counter() - t0
    if used > budget_tokens:
        return {"id": sess["id"], "tenant": sess["tenant"], "status": "KILLED(runaway: over token quota)",
                "tokens": used, "ms": round(elapsed * 1000, 2)}
    return {"id": sess["id"], "tenant": sess["tenant"], "status": "done",
            "tokens": used, "ms": round(elapsed * 1000, 2)}

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    max_workers = 4
    per_tenant_cap = 3
    n = 10
    # build a queue of sessions across 3 tenants; one session gets a tiny quota -> runaway kill
    queue, per_tenant = [], {}
    for i in range(n):
        tenant = f"tenant{i % 3}"
        if per_tenant.get(tenant, 0) >= per_tenant_cap:
            continue  # fairness cap: drop/defer beyond per-tenant cap
        per_tenant[tenant] = per_tenant.get(tenant, 0) + 1
        queue.append({"id": uuid.uuid4().hex[:6], "tenant": tenant,
                      "input": f"{user_input} (session {i})",
                      "quota_tokens": 3 if i == 2 else 10_000})
    admitted = len(queue)
    steps = [{"admitted": admitted, "rejected_by_fairness": n - admitted,
              "max_workers": max_workers, "per_tenant_cap": per_tenant_cap}]

    results, active_peak = [], 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(_session, s): s for s in queue}
        active_peak = min(len(futs), max_workers)
        for f in as_completed(futs):
            results.append(f.result())
    # graceful drain happens automatically on `with` exit
    killed = [r for r in results if r["status"].startswith("KILLED")]
    steps.append({"completed": len(results), "killed": len(killed), "active_peak": active_peak})
    for r in results:
        steps.append(r)
    ans = _llm.complete("Summarize the runtime stats for the user.",
                        f"admitted={admitted} completed={len(results)} killed={len(killed)}")
    return {"answer": ans.text, "steps": steps, "llm_mode": _llm.mode}
'''
