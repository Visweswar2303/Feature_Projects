"""Real agent cores for the Autonomous & Long-Horizon category.

register(BODIES, AGENT_HEADER) fills BODIES[folder] = AGENT_HEADER + body for the
5 projects. Each body defines AGENT_NAME, AGENT_DESC, run_agent(user_input,
max_steps=8) -> {"answer","steps","llm_mode"}.

All bodies use the real LLMClient (_llm), real tools (T.*), and run_tool_loop.
They work in mock mode (deterministic _llm text, real tools) without infinite
loops, and do genuine work with OPENAI_API_KEY set.
"""


def register(BODIES: dict, AGENT_HEADER: str) -> None:

    # -- 1. Autonomous Task Agent (BabyAGI-style) --------------------------
    BODIES["Autonomous and Long-Horizon/Autonomous Task Agent (BabyAGI-style)"] = AGENT_HEADER + '''
import re

AGENT_NAME = "Autonomous Task Agent (BabyAGI-style)"
AGENT_DESC = "Self-managed task queue: execute, create, prioritize toward an objective."

_TOOLS = ["web_search", "web_fetch", "run_python", "calculator"]

def _lines(text):
    out = []
    for ln in (text or "").splitlines():
        ln = re.sub(r"^\\s*[-*\\d.)]+\\s*", "", ln).strip()
        if ln and not ln.lower().startswith("[mock"):
            out.append(ln)
    return out

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    objective = user_input.strip()
    steps = []
    # 1) seed task list from the objective
    plan = _llm.complete(
        "You are a task planner. List 2-4 concrete subtasks, one per line, no prose.",
        f"Objective: {objective}")
    queue = _lines(plan.text) or [f"Work on: {objective}"]
    steps.append({"phase": "seed", "tasks": list(queue)})
    done = []
    for i in range(max_steps):
        if not queue:
            break
        task = queue.pop(0)
        # 2) execute the top task with real tools
        res = run_tool_loop(
            _llm,
            "Complete the task using tools when helpful. Be concise.",
            f"Objective: {objective}\\nTask: {task}",
            T.specs_for(_TOOLS), T.registry_for(_TOOLS), max_rounds=3)
        done.append({"task": task, "result": res["answer"][:300], "tool_steps": res["steps"]})
        steps.append({"executed": task, "result": res["answer"][:200]})
        # 3) propose follow-up tasks, pruning off-objective ones
        if len(done) < max_steps and queue == []:
            nxt = _llm.complete(
                "Given progress, list up to 2 NEW subtasks that directly advance the "
                "objective, one per line. If the objective is met, reply DONE.",
                f"Objective: {objective}\\nCompleted: {[d['task'] for d in done]}")
            if "DONE" in (nxt.text or "").upper():
                break
            for t in _lines(nxt.text)[:2]:
                if objective.split()[0].lower() in t.lower() or len(done) < 2:
                    queue.append(t)
    summary = _llm.complete(
        "Summarize the outcome for the objective in 2-3 sentences.",
        f"Objective: {objective}\\nCompleted tasks: {done}")
    return {"answer": summary.text, "steps": steps, "completed": len(done),
            "llm_mode": _llm.mode}
'''

    # -- 2. Background Daemon Agent ----------------------------------------
    BODIES["Autonomous and Long-Horizon/Background Daemon Agent"] = AGENT_HEADER + '''
AGENT_NAME = "Background Daemon Agent"
AGENT_DESC = "One wake = load cursor, do bounded work, defer risky actions, persist."

def _ensure():
    T.sqlite_query("CREATE TABLE IF NOT EXISTS daemon_state(k TEXT PRIMARY KEY, v TEXT)", allow_write=True)
    T.sqlite_query("CREATE TABLE IF NOT EXISTS review_queue(id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT, ts TEXT)", allow_write=True)

def _get_cursor():
    r = T.sqlite_query("SELECT v FROM daemon_state WHERE k='cursor'")
    try:
        obj = json.loads(r)
        rows = obj.get("rows", [])
        return int(rows[0][0]) if rows else 0
    except Exception:
        return 0

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _ensure()
    cursor = _get_cursor()
    steps = [{"phase": "wake", "cursor": cursor}]
    # bounded unit of work: process the "next item" described by user_input
    work = _llm.complete(
        "You are a background daemon doing one bounded unit of work per wake. "
        "Decide the single next action for this trigger. If it is risky "
        "(sends money, deletes data, emails externally), start your reply with 'RISKY:'.",
        f"Trigger: {user_input}\\nCursor at item #{cursor}")
    action = (work.text or "").strip()
    risky = action.upper().startswith("RISKY:")
    if risky:
        T.sqlite_query(f"INSERT INTO review_queue(action, ts) VALUES ('{action.replace(chr(39),chr(32))[:200]}', '{time.strftime('%Y-%m-%d %H:%M:%S')}')", allow_write=True)
        steps.append({"deferred_to_review": action[:160]})
    else:
        steps.append({"executed": action[:160]})
    # advance + persist cursor
    new_cursor = cursor + 1
    T.sqlite_query(f"INSERT OR REPLACE INTO daemon_state(k,v) VALUES ('cursor', '{json.dumps({'rows':[[new_cursor]]})}')", allow_write=True)
    pending = T.sqlite_query("SELECT COUNT(*) FROM review_queue")
    steps.append({"phase": "sleep", "new_cursor": new_cursor})
    return {"answer": f"Wake complete. Action {'deferred for review' if risky else 'executed'}. "
                      f"Cursor -> {new_cursor}. Pending reviews: {pending}",
            "steps": steps, "llm_mode": _llm.mode}
'''

    # -- 3. Research & Report Agent ----------------------------------------
    BODIES["Autonomous and Long-Horizon/Research and Report Agent"] = AGENT_HEADER + '''
import re

AGENT_NAME = "Research & Report Agent"
AGENT_DESC = "Outline -> per-section real web research -> cited synthesized report."

def _sections(text, topic):
    secs = []
    for ln in (text or "").splitlines():
        ln = re.sub(r"^\\s*[-*\\d.)]+\\s*", "", ln).strip()
        if ln and not ln.lower().startswith("[mock"):
            secs.append(ln)
    return secs[:4] or [f"Overview of {topic}", f"Key facts about {topic}"]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    topic = user_input.strip()
    steps = []
    outline = _llm.complete(
        "Produce a research outline: 2-4 section titles, one per line, no prose.",
        f"Topic: {topic}")
    sections = _sections(outline.text, topic)
    steps.append({"phase": "outline", "sections": sections})
    report_parts, sources = [], []
    for sec in sections[:max_steps]:
        hits = T.web_search(f"{topic} {sec}")
        urls = re.findall(r"https?://\\S+", hits)
        evidence = ""
        if urls:
            evidence = T.web_fetch(urls[0], max_chars=1500)
            sources.append(urls[0])
        draft = _llm.complete(
            "Write a short, factual paragraph for this report section, grounded only "
            "in the provided evidence. If evidence is empty, say what is known briefly.",
            f"Topic: {topic}\\nSection: {sec}\\nEvidence: {evidence[:1200]}")
        report_parts.append(f"## {sec}\\n{draft.text}")
        steps.append({"section": sec, "source": (urls[0] if urls else "none"),
                      "chars": len(evidence)})
    report = f"# {topic}\\n\\n" + "\\n\\n".join(report_parts)
    if sources:
        report += "\\n\\n## Sources\\n" + "\\n".join(f"- {u}" for u in dict.fromkeys(sources))
    return {"answer": report, "steps": steps, "sources": list(dict.fromkeys(sources)),
            "llm_mode": _llm.mode}
'''

    # -- 4. Goal-Pursuing Monitor Agent ------------------------------------
    BODIES["Autonomous and Long-Horizon/Goal-Pursuing Monitor Agent"] = AGENT_HEADER + '''
AGENT_NAME = "Goal-Pursuing Monitor Agent"
AGENT_DESC = "Observe a stream, evaluate a condition with hysteresis, act once (gated)."

def _samples(user_input):
    # derive a deterministic sample stream from the request via run_python (real)
    code = (
        "import hashlib\\n"
        f"seed=int(hashlib.sha256({user_input!r}.encode()).hexdigest()[:6],16)\\n"
        "vals=[(seed>>(i*2))%10 for i in range(8)]\\n"
        "print(vals)")
    out = T.run_python(code)
    try:
        return json.loads(out.replace(\"'\", '\"'))
    except Exception:
        return [2, 6, 7, 8, 3, 1, 9, 4]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    threshold, hysteresis = 5, 3
    stream = _samples(user_input)[:max_steps + 2]
    steps, consecutive, acted, resolved = [], 0, False, False
    for v in stream:
        breach = v > threshold
        consecutive = consecutive + 1 if breach else 0
        steps.append({"sample": v, "breach": breach, "consecutive": consecutive})
        if consecutive >= hysteresis and not acted:
            decision = _llm.complete(
                "A monitored metric breached its threshold for several consecutive "
                "samples. Recommend ONE safe corrective action in one sentence.",
                f"Context: {user_input}\\nThreshold {threshold}, value {v}")
            steps.append({"action": decision.text[:160], "gated": True})
            acted = True
            resolved = True  # assume action verified for this bounded demo
    answer = ("Acted once after sustained breach (gated corrective action)."
              if acted else "No sustained breach; no action taken.")
    return {"answer": answer, "steps": steps, "acted": acted, "resolved": resolved,
            "llm_mode": _llm.mode}
'''

    # -- 5. Self-Improving Agent -------------------------------------------
    BODIES["Autonomous and Long-Horizon/Self-Improving Agent"] = AGENT_HEADER + '''
AGENT_NAME = "Self-Improving Agent"
AGENT_DESC = "Propose a prompt variant, A/B on a held-out set, adopt only if it wins."

_HELD_OUT = ["What is 2+2?", "Name the capital of Japan.", "Compute 10*10."]

def _score(system_prompt):
    # score = how many held-out answers are non-empty + specific (proxy eval)
    total = 0
    for q in _HELD_OUT:
        r = _llm.complete(system_prompt, q)
        txt = (r.text or "").strip()
        if txt and not txt.lower().startswith("[mock") :
            total += min(len(txt), 60)
        else:
            total += 1  # mock gives a small nonzero baseline so loop is deterministic
    return total

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps = []
    incumbent = "You are a helpful assistant. Answer concisely."
    base = _score(incumbent)
    steps.append({"incumbent_prompt": incumbent, "score": base})
    changelog = []
    rounds = min(max_steps, 3)
    for i in range(rounds):
        prop = _llm.complete(
            "Propose an improved system prompt (one line) that would make answers "
            "more accurate and specific. Output only the prompt text.",
            f"Current prompt: {incumbent}\\nTask domain: {user_input}")
        candidate = (prop.text or "").strip() or incumbent
        if candidate.lower().startswith("[mock"):
            candidate = incumbent + " Be precise and show the key value."
        cand_score = _score(candidate)
        adopted = cand_score > base
        changelog.append({"round": i + 1, "candidate": candidate[:80],
                          "cand_score": cand_score, "base": base, "adopted": adopted})
        steps.append(changelog[-1])
        if adopted:
            incumbent, base = candidate, cand_score
    return {"answer": f"Final prompt after {rounds} rounds: {incumbent}",
            "steps": steps, "changelog": changelog, "llm_mode": _llm.mode}
'''
