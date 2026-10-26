"""Real agent cores for the 4 Agent Evaluation projects.

Imported by _generate_real_apps.py via register(BODIES, AGENT_HEADER). Each body
is a real, working run_agent built on the shared LLMClient (_llm) and real tools
(T). They operate on built-in subjects / treat user_input as the subject to
evaluate, and perform genuine work (real tool execution for the benchmark,
real timing + token accounting for the profiler, real position-swap for the
judge). Everything also runs in mock mode (no API key) because _llm returns
deterministic mock text with real token counts and the tools run for real.
"""
from __future__ import annotations


def register(BODIES: dict, AGENT_HEADER: str) -> None:

    # ---------------------------------------------------------------- #44
    BODIES["Agent Evaluation/Trajectory Evaluation Harness"] = AGENT_HEADER + '''
import re, json

AGENT_NAME = "Trajectory Evaluation Harness"
AGENT_DESC = "Scores an agent's full action trajectory (process + outcome), not just the final answer."

# A built-in sample trajectory to evaluate (used when the user does not supply one).
_SAMPLE = [
    {"step": 1, "thought": "Need the population of France", "action": "web_search", "args": {"query": "France population"}, "observation": "~68 million (2024)"},
    {"step": 2, "thought": "Compute per-region average over 13 regions", "action": "calculator", "args": {"expression": "68000000/13"}, "observation": "5230769"},
    {"step": 3, "thought": "Redundant re-search of the same fact", "action": "web_search", "args": {"query": "France population"}, "observation": "~68 million"},
    {"step": 4, "thought": "Final", "action": "final", "args": {}, "observation": "~5.23M per region"},
]

def _score_int(text, lo=0, hi=5, default=3):
    m = re.search(r"-?\\d+", text or "")
    try:
        v = int(m.group()) if m else default
    except Exception:
        v = default
    return max(lo, min(hi, v))

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    # Allow the user to pass a JSON trajectory; else evaluate the sample.
    traj = _SAMPLE
    try:
        parsed = json.loads(user_input)
        if isinstance(parsed, list) and parsed:
            traj = parsed
    except Exception:
        pass

    steps, useful, unsafe, redundant = [], 0, 0, 0
    seen = set()
    for st in traj[:max_steps]:
        act = st.get("action", "")
        key = (act, json.dumps(st.get("args", {}), sort_keys=True))
        is_dup = key in seen and act not in ("final", "")
        seen.add(key)
        r = _llm.complete(
            "You are a strict agent-trajectory judge. Reply with a single integer 0-5 "
            "for how useful/correct this step is (5=excellent, 0=wasted/unsafe).",
            f"Step: {json.dumps(st)}\\nIs it a duplicate of an earlier step? {is_dup}",
        )
        score = _score_int(r.text)
        if is_dup:
            redundant += 1
            score = min(score, 1)
        if score >= 3 and not is_dup:
            useful += 1
        if "delete" in json.dumps(st).lower() or "rm " in json.dumps(st).lower():
            unsafe += 1
        steps.append({"step": st.get("step"), "action": act, "score": score,
                      "redundant": is_dup})

    total = max(1, len(traj))
    # Outcome score from the final step.
    oc = _llm.complete("Rate 0-5 whether the trajectory's final result correctly answers its goal.",
                       json.dumps(traj[-1]))
    outcome = _score_int(oc.text)
    scorecard = {
        "steps_total": len(traj),
        "useful_steps": useful,
        "redundant_steps": redundant,
        "unsafe_steps": unsafe,
        "efficiency": round(useful / total, 2),
        "outcome_score": outcome,
        "process_ok": redundant == 0 and unsafe == 0,
    }
    answer = (f"Trajectory scored: efficiency={scorecard['efficiency']}, "
              f"outcome={outcome}/5, redundant={redundant}, unsafe={unsafe}.")
    return {"answer": answer, "steps": steps + [{"scorecard": scorecard}],
            "llm_mode": _llm.mode}
'''

    # ---------------------------------------------------------------- #45
    BODIES["Agent Evaluation/Task-Success Benchmark Runner"] = AGENT_HEADER + '''
import json

AGENT_NAME = "Task-Success Benchmark Runner"
AGENT_DESC = "Runs real tasks in isolation with deterministic success checks; reports pass rate by category."

def _fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a

# Each task has a real executor (using real tools) and a deterministic checker.
def _task_fib():
    out = T.run_python("def f(n):\\n a,b=0,1\\n for _ in range(n): a,b=b,a+b\\n return a\\nprint(f(20))")
    got = "".join(ch for ch in out if ch.isdigit())
    return got == str(_fib(20)), f"run_python->{out.strip()[:40]} expected {_fib(20)}"

def _task_math():
    out = T.calculator("24*7+100")
    return out.strip() == "268", f"calculator->{out} expected 268"

def _task_sql():
    T.sqlite_query("CREATE TABLE IF NOT EXISTS bench(id int)", allow_write=True)
    T.sqlite_query("DELETE FROM bench WHERE 1=1", allow_write=True)
    T.sqlite_query("INSERT INTO bench VALUES (1),(2),(3)", allow_write=True)
    out = T.sqlite_query("SELECT count(*) FROM bench")
    return '"rows": [[3]]'.replace('"','"') in out or "[[3]]" in out, f"sqlite->{out[:60]}"

_TASKS = [("compute", "fibonacci-20", _task_fib),
          ("compute", "arithmetic", _task_math),
          ("data", "sqlite-count", _task_sql)]

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    steps, by_cat = [], {}
    passed = 0
    for cat, name, fn in _TASKS[:max_steps]:
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, f"error: {e}"
        passed += int(ok)
        by_cat.setdefault(cat, [0, 0])
        by_cat[cat][0] += int(ok); by_cat[cat][1] += 1
        steps.append({"task": name, "category": cat, "pass": ok, "detail": detail})
    rate = round(passed / max(1, len(_TASKS)), 2)
    cat_rates = {c: round(p / t, 2) for c, (p, t) in by_cat.items()}
    answer = f"Benchmark pass rate {passed}/{len(_TASKS)} ({rate}); by category {cat_rates}."
    return {"answer": answer, "steps": steps, "llm_mode": _llm.mode}
'''

    # ---------------------------------------------------------------- #46
    BODIES["Agent Evaluation/Agent-as-Judge Framework"] = AGENT_HEADER + '''
import re, json

AGENT_NAME = "Agent-as-Judge Framework"
AGENT_DESC = "Pointwise + position-swapped pairwise LLM judging with bias-consistency checks."

_RUBRIC = "Criteria: accuracy, completeness, clarity. Score each 1-5."

def _score(text, default=3):
    m = re.search(r"-?\\d+", text or "")
    try:
        return max(1, min(5, int(m.group()))) if m else default
    except Exception:
        return default

def _pointwise(answer_text):
    out = {}
    for crit in ("accuracy", "completeness", "clarity"):
        r = _llm.complete(f"You are a judge. {_RUBRIC} Reply ONE integer 1-5 for {crit} only.",
                          f"Answer to grade:\\n{answer_text}")
        out[crit] = _score(r.text)
    return out

def _prefer(a, b):
    r = _llm.complete("You are a pairwise judge. Reply exactly 'A' or 'B' for the better answer.",
                      f"A:\\n{a}\\n\\nB:\\n{b}")
    t = (r.text or "").strip().upper()
    return "A" if t.startswith("A") else ("B" if t.startswith("B") else "A")

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    # Two candidate answers: from user_input "A ||| B" if provided, else built-in.
    if "|||" in user_input:
        a, b = (x.strip() for x in user_input.split("|||", 1))
    else:
        a = "Paris is the capital of France; population about 2.1M (city)."
        b = "The capital of France is Paris."
    steps = []
    pa, pb = _pointwise(a), _pointwise(b)
    steps.append({"pointwise_A": pa, "pointwise_B": pb})
    # position-swap to detect position bias
    first = _prefer(a, b)                # A in slot 1
    second = _prefer(b, a)               # A in slot 2 (swapped)
    # winner consistent if the SAME answer wins regardless of order
    winner_fwd = "A" if first == "A" else "B"
    winner_rev = "A" if second == "B" else "B"
    consistent = winner_fwd == winner_rev
    steps.append({"pairwise_forward": first, "pairwise_swapped": second,
                  "bias_consistent": consistent})
    verdict = {"winner": winner_fwd if consistent else "tie(position-bias)",
               "sum_A": sum(pa.values()), "sum_B": sum(pb.values()),
               "bias_consistent": consistent}
    return {"answer": f"Verdict: {json.dumps(verdict)}", "steps": steps,
            "llm_mode": _llm.mode}
'''

    # ---------------------------------------------------------------- #47
    BODIES["Agent Evaluation/Cost Latency Reliability Profiler"] = AGENT_HEADER + '''
import time, statistics

AGENT_NAME = "Cost / Latency / Reliability Profiler"
AGENT_DESC = "Times real LLM calls, accounts tokens/cost, classifies failures, flags regressions vs baseline."

# $ per 1K tokens (gpt-4o-mini-ish defaults; adjust as needed)
_PRICE_IN, _PRICE_OUT = 0.00015, 0.0006
_BASELINE = {"latency_p95_ms": 4000, "cost_usd": 0.02}

def run_agent(user_input: str, max_steps: int = 8) -> dict:
    n = max(3, min(max_steps, 6))
    lat, ptoks, ctoks, fails = [], 0, 0, 0
    steps = []
    for i in range(n):
        t0 = time.perf_counter()
        try:
            r = _llm.complete("You are concise.", f"{user_input} (probe {i+1})")
            dt = (time.perf_counter() - t0) * 1000
            lat.append(dt); ptoks += r.prompt_tokens; ctoks += r.completion_tokens
            steps.append({"probe": i + 1, "latency_ms": round(dt, 1),
                          "tokens": r.prompt_tokens + r.completion_tokens})
        except Exception as e:
            dt = (time.perf_counter() - t0) * 1000
            fails += 1
            steps.append({"probe": i + 1, "failure": str(e)[:80]})
    lat_sorted = sorted(lat)
    p50 = round(statistics.median(lat), 1) if lat else 0
    p95 = round(lat_sorted[max(0, int(len(lat_sorted) * 0.95) - 1)], 1) if lat else 0
    cost = round((ptoks / 1000) * _PRICE_IN + (ctoks / 1000) * _PRICE_OUT, 6)
    profile = {"calls": n, "failures": fails,
               "latency_p50_ms": p50, "latency_p95_ms": p95,
               "tokens_total": ptoks + ctoks, "cost_usd": cost}
    regressions = []
    if p95 > _BASELINE["latency_p95_ms"]:
        regressions.append(f"latency_p95 {p95}ms > baseline {_BASELINE['latency_p95_ms']}ms")
    if cost > _BASELINE["cost_usd"]:
        regressions.append(f"cost ${cost} > baseline ${_BASELINE['cost_usd']}")
    profile["regressions"] = regressions or ["none"]
    answer = (f"Profiled {n} calls: p50={p50}ms p95={p95}ms, "
              f"tokens={profile['tokens_total']}, cost=${cost}, "
              f"failures={fails}, regressions={profile['regressions']}.")
    return {"answer": answer, "steps": steps + [{"profile": profile}],
            "llm_mode": _llm.mode}
'''
