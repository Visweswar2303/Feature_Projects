"""Real agent cores for the 7 Multi-Agent Orchestration projects.

Each body is injected as app/agent.py by _generate_real_apps.py. The provided
AGENT_HEADER already imports:
    from .llm import LLMClient, run_tool_loop
    from . import tools as T
    _llm = LLMClient()
and `json, time, hashlib`. Bodies add `import re` where needed.

Every body: real multi-agent orchestration via _llm.complete(persona, ctx) for
each agent turn, and run_tool_loop(...) for workers that need real tools
(web/python/calc/sqlite). All loops are hard-capped and parse defensively so
they terminate cleanly in mock mode (no API key) as well as real mode.
"""
from __future__ import annotations


def register(BODIES: dict, AGENT_HEADER: str) -> None:

    # ----------------------------------------------------------------- #27
    BODIES["Multi-Agent Orchestration/Supervisor-Worker System"] = AGENT_HEADER + r'''
import re
AGENT_NAME = "Supervisor-Worker System"
AGENT_DESC = "A supervisor routes sub-tasks to specialist worker agents, then aggregates."

_WORKERS = {
    "researcher": (["web_search", "web_fetch"], "You are a research specialist. Gather facts for the sub-task and report findings concisely."),
    "coder":      (["run_python", "calculator"], "You are a coding specialist. Use run_python to compute/verify. Report the result."),
    "writer":     ([], "You are a writing specialist. Produce clear prose for the sub-task."),
}

def _worker(name, sub_task):
    tools, sysp = _WORKERS[name]
    if tools:
        out = run_tool_loop(_llm, sysp, sub_task, T.specs_for(tools), T.registry_for(tools), max_rounds=4)
        return out["answer"]
    return _llm.complete(sysp, sub_task).text

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps, results = [], []
    seen = []
    for turn in range(max_steps):
        ctx = (f"Task: {user_input}\nResults so far: {results}\n"
               f"Workers available: {list(_WORKERS)}.\n"
               "Reply with exactly one line: either 'ROUTE <worker>: <sub_task>' "
               "or 'FINISH: <final answer>'.")
        decision = _llm.complete("You are the supervisor. Decompose and route work; finish when done.", ctx).text.strip()
        m = re.search(r"ROUTE\s+(\w+)\s*:\s*(.+)", decision, re.I)
        if not m or turn == max_steps - 1:
            # finish (explicit, or forced at cap, or mock text with no ROUTE)
            fin = re.sub(r"^FINISH:\s*", "", decision, flags=re.I)
            if not re.match(r"FINISH", decision, re.I):
                fin = _llm.complete("Synthesize a final answer from the worker results.",
                                    f"Task: {user_input}\nResults: {results}").text
            steps.append({"supervisor": "finish"})
            return {"answer": fin, "steps": steps, "llm_mode": _llm.mode}
        worker = m.group(1).lower()
        sub = m.group(2).strip()
        if worker not in _WORKERS:
            worker = "researcher"
        key = (worker, sub)
        if seen.count(key) >= 1:   # routing-loop guard
            steps.append({"guard": f"repeat route to {worker} suppressed"})
            break
        seen.append(key)
        res = _worker(worker, sub)
        results.append({worker: res[:300]})
        steps.append({"route": worker, "sub_task": sub[:120], "result": res[:200]})
    final = _llm.complete("Synthesize a final answer.", f"Task: {user_input}\nResults: {results}").text
    return {"answer": final, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #28
    BODIES["Multi-Agent Orchestration/Debate Critic System"] = AGENT_HEADER + r'''
AGENT_NAME = "Debate / Critic System"
AGENT_DESC = "Proposer and critic iterate across rounds; a judge issues the final verdict."

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    rounds = max(1, min(max_steps, 3))
    steps = []
    answer = _llm.complete("You are the Proposer. Answer the question with a brief rationale.", user_input).text
    steps.append({"round": 0, "proposer": answer[:200]})
    prev = ""
    for r in range(1, rounds + 1):
        critique = _llm.complete(
            "You are the Critic. Raise specific, grounded objections to the answer. "
            "If you have no real objection, reply 'CONCEDE'.",
            f"Question: {user_input}\nAnswer: {answer}").text
        steps.append({"round": r, "critic": critique[:200]})
        if "CONCEDE" in critique.upper() or critique.strip() == prev.strip():
            steps.append({"round": r, "convergence": True})
            break
        prev = critique
        answer = _llm.complete(
            "You are the Proposer. Revise your answer to address each objection.",
            f"Question: {user_input}\nCurrent answer: {answer}\nObjections: {critique}").text
        steps.append({"round": r, "revision": answer[:200]})
    verdict = _llm.complete(
        "You are the Judge. Given the debate, state the final, best-supported answer.",
        f"Question: {user_input}\nFinal proposer answer: {answer}").text
    return {"answer": verdict, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #29
    BODIES["Multi-Agent Orchestration/Hierarchical Agent Teams"] = AGENT_HEADER + r'''
import re
AGENT_NAME = "Hierarchical Agent Teams"
AGENT_DESC = "Top supervisor delegates to team sub-supervisors, each running their own workers; results roll up."

def _worker(sysp, sub, tools):
    if tools:
        return run_tool_loop(_llm, sysp, sub, T.specs_for(tools), T.registry_for(tools), max_rounds=3)["answer"]
    return _llm.complete(sysp, sub).text

def _team(team_name, sub_task, depth, max_depth, steps):
    # sub-supervisor splits its sub_task into up to 2 worker tasks
    split = _llm.complete(
        f"You are the {team_name} sub-supervisor. List up to 2 concrete worker tasks, one per line.",
        sub_task).text
    tasks = [l.strip("-* \t") for l in split.splitlines() if l.strip()][:2] or [sub_task]
    results = []
    for t in tasks:
        if depth < max_depth and len(t) > 0 and "sub" in team_name.lower():
            results.append(_team(team_name + "/sub", t, depth + 1, max_depth, steps))
        else:
            res = _worker(f"You are a {team_name} worker.", t, ["web_search", "run_python"])
            results.append(res[:200])
            steps.append({"team": team_name, "worker_task": t[:100], "result": res[:160]})
    roll = _llm.complete(f"You are the {team_name} sub-supervisor. Aggregate your workers' results.",
                         f"Task: {sub_task}\nResults: {results}").text
    steps.append({"team": team_name, "rollup": roll[:200]})
    return roll

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps = []
    split = _llm.complete(
        "You are the top supervisor. Split the task into exactly 2 team sub-tasks, one per line "
        "(e.g. 'backend: ...' and 'frontend: ...').", user_input).text
    teams = [l.strip("-* \t") for l in split.splitlines() if l.strip()][:2] or [user_input, user_input]
    team_results = []
    for i, tsub in enumerate(teams):
        tname = tsub.split(":", 1)[0].strip()[:20] or f"team{i+1}"
        team_results.append(_team(tname, tsub, depth=1, max_depth=2, steps=steps))
    final = _llm.complete("You are the top supervisor. Produce the final deliverable from the teams.",
                          f"Task: {user_input}\nTeam results: {team_results}").text
    return {"answer": final, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #30
    BODIES["Multi-Agent Orchestration/Swarm Handoff Agents"] = AGENT_HEADER + r'''
import re
AGENT_NAME = "Swarm / Handoff Agents"
AGENT_DESC = "Peer agents hand control to each other via explicit handoffs (no central supervisor)."

_PEERS = {
    "triage":  "You are Triage. Decide who should handle the request.",
    "billing": "You are Billing support. Resolve billing/charge/refund issues.",
    "tech":    "You are Tech support. Resolve crashes/bugs/technical issues.",
}

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    owner = "triage"
    steps = [{"entry": owner}]
    chain = [owner]
    resolved = []
    for hop in range(max_steps):
        ctx = (f"Request: {user_input}\nWork done: {resolved}\n"
               f"Peers: {list(_PEERS)}.\n"
               "Either resolve your part then reply 'HANDLE: <result>', "
               "or reply 'HANDOFF <peer>' if a peer is better suited.")
        out = _llm.complete(_PEERS[owner], ctx).text.strip()
        m = re.search(r"HANDOFF\s+(\w+)", out, re.I)
        if m and hop < max_steps - 1:
            nxt = m.group(1).lower()
            if nxt not in _PEERS:
                nxt = "tech"
            # ping-pong guard: A->B->A
            if len(chain) >= 2 and chain[-2] == nxt:
                steps.append({"guard": f"ping-pong {owner}<->{nxt} broken"})
                resolved.append(_llm.complete(_PEERS[owner], f"Resolve directly: {user_input}").text[:200])
                break
            steps.append({"handoff": f"{owner} -> {nxt}"})
            owner = nxt
            chain.append(owner)
            continue
        res = re.sub(r"^HANDLE:\s*", "", out, flags=re.I)
        resolved.append({owner: res[:200]})
        steps.append({"handled_by": owner, "result": res[:200]})
        break
    answer = _llm.complete("Summarize the resolution for the user.",
                           f"Request: {user_input}\nResolution: {resolved}\nHandoff chain: {chain}").text
    return {"answer": answer, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #31
    BODIES["Multi-Agent Orchestration/Blackboard Collaboration System"] = AGENT_HEADER + r'''
AGENT_NAME = "Blackboard Collaboration System"
AGENT_DESC = "Agents opportunistically contribute to a shared blackboard until the problem is solved."

# knowledge sources: (name, trigger(blackboard)->bool, persona)
def _sources():
    return [
        ("observer",  lambda bb: "observations" not in bb,
         "You are the Observer. List the key observations/symptoms from the problem."),
        ("analyst",   lambda bb: "observations" in bb and "candidates" not in bb,
         "You are the Analyst. Given observations, list candidate causes/approaches."),
        ("resolver",  lambda bb: "candidates" in bb and "solution" not in bb,
         "You are the Resolver. Given candidates, state the final solution."),
    ]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    bb = {"problem": user_input}
    steps = []
    keys = ["observations", "candidates", "solution"]
    for cycle in range(max_steps):
        progressed = False
        for i, (name, trigger, persona) in enumerate(_sources()):
            if trigger(bb):
                contribution = _llm.complete(persona, f"Blackboard: {bb}").text
                bb[keys[i]] = contribution[:300]
                steps.append({"cycle": cycle, "agent": name, "wrote": keys[i],
                              "contribution": contribution[:160]})
                progressed = True
                break
        if "solution" in bb:
            steps.append({"status": "solved"})
            break
        if not progressed:
            steps.append({"status": "no-progress (stuck)"})
            break
    answer = bb.get("solution") or _llm.complete("Summarize the blackboard into an answer.", str(bb)).text
    return {"answer": answer, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #32
    BODIES["Multi-Agent Orchestration/Role-Playing Crew"] = AGENT_HEADER + r'''
AGENT_NAME = "Role-Playing Crew"
AGENT_DESC = "Researcher -> Analyst -> Writer -> Reviewer pipeline with a bounded rework loop."

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps = []
    artifact = {"task": user_input}
    # researcher (real web tools)
    research = run_tool_loop(_llm, "You are the Researcher. Gather sources/facts for the task.",
                             user_input, T.specs_for(["web_search", "web_fetch"]),
                             T.registry_for(["web_search", "web_fetch"]), max_rounds=3)["answer"]
    artifact["research"] = research[:400]
    steps.append({"role": "researcher", "out": research[:160]})
    # analyst
    analysis = _llm.complete("You are the Analyst. Turn the research into structured findings.",
                             str(artifact)).text
    artifact["analysis"] = analysis[:400]
    steps.append({"role": "analyst", "out": analysis[:160]})
    # writer + reviewer rework loop
    max_rework = max(1, min(max_steps, 2))
    draft = _llm.complete("You are the Writer. Write the deliverable from the analysis.", str(artifact)).text
    steps.append({"role": "writer", "draft": draft[:160]})
    for rw in range(max_rework):
        review = _llm.complete(
            "You are the Reviewer. Reply 'ACCEPT' if the draft is complete and supported, "
            "else 'REWORK: <specific notes>'.", f"Task: {user_input}\nDraft: {draft}").text
        steps.append({"role": "reviewer", "verdict": review[:160]})
        if "ACCEPT" in review.upper() or "REWORK" not in review.upper():
            break
        draft = _llm.complete("You are the Writer. Revise the draft per the reviewer notes.",
                              f"Draft: {draft}\nNotes: {review}").text
        steps.append({"role": "writer", "rework": draft[:160]})
    return {"answer": draft, "steps": steps, "llm_mode": _llm.mode}
'''

    # ----------------------------------------------------------------- #33
    BODIES["Multi-Agent Orchestration/Negotiation Market Agents"] = AGENT_HEADER + r'''
import re
AGENT_NAME = "Negotiation / Market Agents"
AGENT_DESC = "Two self-interested agents exchange offers until a deal or deadlock."

def _num(text, default):
    # ignore mock-tag noise like "[MOCK:a039fbd7]" so offline runs stay sane
    cleaned = re.sub(r"\[MOCK:[0-9a-f]+\]", "", text).replace(",", "")
    m = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    return float(m.group()) if m else default

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    # seller wants high, buyer wants low; reservation values
    seller_res, buyer_res = 90.0, 120.0   # overlap -> deal exists
    steps = []
    offer = _num(_llm.complete(
        "You are the Seller. Propose an opening price (a number) for: " + user_input,
        "State a single number.").text, 130.0)
    steps.append({"seller_open": offer})
    deal = None
    rounds = max(2, min(max_steps, 6))
    for r in range(rounds):
        # buyer evaluates
        if offer <= buyer_res:
            deal = offer; steps.append({"buyer": f"accept {offer}"}); break
        counter = _num(_llm.complete(
            f"You are the Buyer (reservation {buyer_res}). The seller asks {offer}. "
            "Counter with a single lower number.", "Number only.").text, max(buyer_res, offer - 10))
        counter = min(counter, offer - 1)
        steps.append({"round": r, "buyer_counter": counter})
        if counter >= seller_res:
            deal = counter; steps.append({"seller": f"accept {counter}"}); break
        # seller concedes toward buyer
        offer = max(seller_res, (offer + counter) / 2)
        steps.append({"round": r, "seller_counter": round(offer, 2)})
    if deal is None:
        return {"answer": "No deal (deadlock within budget).", "steps": steps, "llm_mode": _llm.mode}
    return {"answer": f"Deal reached at {round(deal,2)} (seller res {seller_res}, buyer res {buyer_res}).",
            "steps": steps, "llm_mode": _llm.mode}
'''
