"""Real agent cores for the 6 "Planning and Reasoning" projects.

Each body is a genuine multi-step implementation: it uses _llm.complete(...) for
reasoning and the REAL tools in app/tools.py (run_python actually executes code,
etc.). All loops are bounded by max_steps and parse LLM text defensively so they
behave sanely in mock mode (no API key) as well as real OpenAI mode.

Registered into the generator's BODIES dict via register(BODIES, AGENT_HEADER).
"""
from __future__ import annotations


def register(BODIES: dict, AGENT_HEADER: str) -> None:

    # -- Plan-and-Execute ---------------------------------------------------
    BODIES["Planning and Reasoning/Plan-and-Execute Agent"] = AGENT_HEADER + '''
import re
AGENT_NAME = "Plan-and-Execute Agent"
AGENT_DESC = "Generates an ordered plan, executes each step with real tools, replans the tail on failure."

_TOOLS = ["web_search", "web_fetch", "run_python", "calculator"]

def _make_plan(goal: str) -> list[str]:
    out = _llm.complete(
        "You are a planner. Output a numbered plan (max 5 short steps), one per line.",
        f"Goal: {goal}")
    steps = []
    for line in out.text.splitlines():
        line = line.strip()
        m = re.match(r"^\\s*\\d+[.)]\\s*(.+)$", line)
        if m:
            steps.append(m.group(1).strip())
    if not steps:  # mock/unparseable fallback: single-step plan
        steps = [f"Accomplish the goal: {goal}"]
    return steps[:5]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps_log = []
    plan = _make_plan(user_input)
    steps_log.append({"plan": plan})
    specs, registry = T.specs_for(_TOOLS), T.registry_for(_TOOLS)
    results = []
    executed = 0
    i = 0
    while i < len(plan) and executed < max_steps:
        step = plan[i]
        res = run_tool_loop(_llm, "Execute this single step and report the result.",
                            f"Goal: {user_input}\\nStep: {step}\\nPrior results: {results[-2:]}",
                            specs, registry, max_rounds=3)
        failed = "error" in str(res.get("answer", "")).lower() and not res.get("steps")
        steps_log.append({"step": step, "result": res.get("answer"), "tool_steps": res.get("steps"), "failed": failed})
        results.append(res.get("answer"))
        executed += 1
        if failed and executed < max_steps:  # replan the remaining tail
            tail = _make_plan(f"{user_input} (prior step failed: {step}; results so far: {results})")
            plan = plan[: i + 1] + tail
            steps_log.append({"replan_tail": tail})
        i += 1
    final = _llm.complete("Summarize the outcome for the user based on executed step results.",
                          f"Goal: {user_input}\\nResults: {results}")
    return {"answer": final.text, "steps": steps_log, "llm_mode": _llm.mode}
'''

    # -- Tree-of-Thoughts ---------------------------------------------------
    BODIES["Planning and Reasoning/Tree-of-Thoughts Agent"] = AGENT_HEADER + '''
import re
AGENT_NAME = "Tree-of-Thoughts Agent"
AGENT_DESC = "Explores multiple reasoning branches, scores them, keeps a beam, returns the best path."

def _candidates(problem: str, path: list[str], k: int = 3) -> list[str]:
    out = _llm.complete(
        "Propose distinct next reasoning steps, one per line (max %d). Be concise." % k,
        f"Problem: {problem}\\nReasoning so far: {path}")
    cands = [l.strip(" -*0123456789.)") for l in out.text.splitlines() if l.strip()]
    cands = [c for c in cands if c][:k]
    return cands or [f"Consider an approach to: {problem}"]

def _score(problem: str, path: list[str], thought: str) -> float:
    out = _llm.complete(
        "Rate 0.0-1.0 how promising this next step is toward solving the problem. Reply with just a number.",
        f"Problem: {problem}\\nPath: {path}\\nNext: {thought}")
    m = re.search(r"(\\d+(?:\\.\\d+)?)", out.text)
    try:
        v = float(m.group(1)) if m else 0.5
    except Exception:
        v = 0.5
    return max(0.0, min(1.0, v if v <= 1 else v / 10.0))

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    beam = [([], 0.0)]            # list of (path, score)
    log = []
    depth = min(max_steps, 4)
    for d in range(depth):
        expanded = []
        for path, _ in beam:
            for th in _candidates(user_input, path):
                s = _score(user_input, path, th)
                expanded.append((path + [th], s))
        expanded.sort(key=lambda x: x[1], reverse=True)
        beam = expanded[:3]       # beam width 3
        log.append({"depth": d + 1, "frontier": [{"path": p, "score": round(s, 2)} for p, s in beam]})
    best_path, best_score = beam[0]
    final = _llm.complete("Give the final answer using this best reasoning path.",
                          f"Problem: {user_input}\\nBest path: {best_path}")
    return {"answer": final.text, "steps": log + [{"best_path": best_path, "score": round(best_score, 2)}],
            "llm_mode": _llm.mode}
'''

    # -- Reflexion ----------------------------------------------------------
    BODIES["Planning and Reasoning/Reflexion Self-Reflection Agent"] = AGENT_HEADER + '''
AGENT_NAME = "Reflexion / Self-Reflection Agent"
AGENT_DESC = "Attempts a task, self-critiques failures into lessons, retries with reflections in context."

def _attempt(task: str, reflections: list[str]) -> str:
    out = _llm.complete(
        "Solve the task. Apply these prior lessons: " + (" | ".join(reflections) or "none"),
        task)
    return out.text

def _evaluate(task: str, answer: str) -> tuple[bool, str]:
    out = _llm.complete(
        "Judge if the answer solves the task. Reply 'PASS' or 'FAIL: <reason>'.",
        f"Task: {task}\\nAnswer: {answer}")
    ok = out.text.strip().upper().startswith("PASS")
    return ok, out.text.strip()

def _reflect(task: str, answer: str, feedback: str) -> str:
    out = _llm.complete("Write ONE short lesson (max 1 sentence) to do better next time.",
                        f"Task: {task}\\nAnswer: {answer}\\nFeedback: {feedback}")
    return out.text.strip()[:200]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    trials = min(max_steps, 4)
    reflections, log = [], []
    best = None
    for n in range(trials):
        ans = _attempt(user_input, reflections)
        ok, fb = _evaluate(user_input, ans)
        log.append({"trial": n + 1, "answer": ans[:200], "verdict": fb[:120]})
        best = ans
        if ok:
            break
        lesson = _reflect(user_input, ans, fb)
        reflections.append(lesson)
        log.append({"reflection": lesson})
    return {"answer": best, "steps": log, "llm_mode": _llm.mode}
'''

    # -- Self-Correction Code (REAL execution) ------------------------------
    BODIES["Planning and Reasoning/Self-Correction Code Agent"] = AGENT_HEADER + '''
import re
AGENT_NAME = "Self-Correction Code Agent"
AGENT_DESC = "Writes Python, really runs it in a sandbox, reads errors, and fixes iteratively."

def _extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\\s*(.+?)```", text, flags=re.S)
    if m:
        return m.group(1).strip()
    # mock/plain fallback: a trivial runnable program referencing the task
    return "print('TASK: no code produced in mock mode')"

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    log = []
    iters = min(max_steps, 5)
    code = _extract_code(_llm.complete(
        "Write a complete Python program solving the task. Print the result. Return a ```python code block```.",
        user_input).text)
    output = ""
    for n in range(iters):
        output = T.run_python(code)          # REAL execution
        failed = output.lower().startswith("error") or "[stderr]" in output or "traceback" in output.lower()
        log.append({"iter": n + 1, "code": code[:300], "output": output[:300], "failed": failed})
        if not failed:
            break
        fix = _llm.complete(
            "The program failed. Read the output and return a corrected ```python code block```.",
            f"Task: {user_input}\\nCode:\\n{code}\\nOutput:\\n{output}")
        new_code = _extract_code(fix.text)
        if new_code == code:                 # no-progress stop
            log.append({"note": "no change in code; stopping"})
            break
        code = new_code
    return {"answer": output, "steps": log, "llm_mode": _llm.mode}
'''

    # -- Hierarchical Task Decomposer ---------------------------------------
    BODIES["Planning and Reasoning/Hierarchical Task Decomposer"] = AGENT_HEADER + '''
import re
AGENT_NAME = "Hierarchical Task Decomposer"
AGENT_DESC = "Recursively splits a goal into sub-tasks, solves leaves, aggregates bottom-up (depth/node caps)."

_NODES = {"n": 0}

def _split(task: str) -> list[str]:
    out = _llm.complete(
        "If this task is simple, reply 'LEAF'. Otherwise list 2-3 sub-tasks, one per line.",
        task)
    if out.text.strip().upper().startswith("LEAF"):
        return []
    subs = [l.strip(" -*0123456789.)") for l in out.text.splitlines() if l.strip()]
    return [s for s in subs if s][:3]

def _solve_leaf(task: str) -> str:
    return _llm.complete("Solve this atomic sub-task concisely.", task).text

def _solve(task: str, depth: int, max_depth: int, max_nodes: int, log: list) -> str:
    _NODES["n"] += 1
    if depth >= max_depth or _NODES["n"] >= max_nodes:
        return _solve_leaf(task)
    subs = _split(task)
    if not subs:
        r = _solve_leaf(task)
        log.append({"depth": depth, "leaf": task[:80], "result": r[:120]})
        return r
    log.append({"depth": depth, "task": task[:80], "subtasks": subs})
    child_results = [f"{s} => {_solve(s, depth + 1, max_depth, max_nodes, log)}" for s in subs]
    agg = _llm.complete("Combine the sub-task results into one answer for the parent task.",
                        f"Task: {task}\\nSub-results: {child_results}")
    return agg.text

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    _NODES["n"] = 0
    log = []
    answer = _solve(user_input, 0, max_depth=min(max_steps, 3), max_nodes=12, log=log)
    return {"answer": answer, "steps": log + [{"nodes_expanded": _NODES["n"]}], "llm_mode": _llm.mode}
'''

    # -- Goal-Conditioned Planning ------------------------------------------
    BODIES["Planning and Reasoning/Goal-Conditioned Planning Agent"] = AGENT_HEADER + '''
AGENT_NAME = "Goal-Conditioned Planning Agent"
AGENT_DESC = "Derives explicit success criteria and only stops when every criterion is objectively met."

_TOOLS = ["web_search", "web_fetch", "run_python", "calculator"]

def _criteria(goal: str) -> list[str]:
    out = _llm.complete(
        "List 2-4 concrete, checkable success criteria for the goal, one per line.",
        f"Goal: {goal}")
    crit = [l.strip(" -*0123456789.)") for l in out.text.splitlines() if l.strip()]
    return [c for c in crit if c][:4] or [f"The goal is satisfied: {goal}"]

def _check(goal: str, criterion: str, work: list) -> bool:
    out = _llm.complete("Is this criterion satisfied by the work so far? Reply 'YES' or 'NO'.",
                        f"Goal: {goal}\\nCriterion: {criterion}\\nWork: {work[-3:]}")
    return out.text.strip().upper().startswith("YES")

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    criteria = _criteria(user_input)
    log = [{"criteria": criteria}]
    specs, registry = T.specs_for(_TOOLS), T.registry_for(_TOOLS)
    work = []
    for step in range(max_steps):
        unmet = [c for c in criteria if not _check(user_input, c, work)]
        log.append({"step": step + 1, "unmet": unmet})
        if not unmet:
            break
        res = run_tool_loop(_llm, "Advance toward satisfying the first unmet criterion.",
                            f"Goal: {user_input}\\nUnmet: {unmet[0]}\\nWork: {work[-2:]}",
                            specs, registry, max_rounds=3)
        work.append(res.get("answer"))
        if _llm.mode == "mock":   # mock can't truly satisfy a judge; stop after one pass
            break
    final = _llm.complete("Give the final answer and note which criteria are met.",
                          f"Goal: {user_input}\\nWork: {work}\\nCriteria: {criteria}")
    return {"answer": final.text, "steps": log + [{"work": work}], "llm_mode": _llm.mode}
'''
