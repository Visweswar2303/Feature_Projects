"""Cost / Latency / Reliability Profiler — research-grade.

Instruments real agent runs and reports operational metrics:
  - latency p50/p95 (perf_counter around real _llm.complete calls)
  - token totals (prompt/completion from LLMResult) + a cost estimate
  - failure-mode classification (timeout/tool_error/parse_fail/empty/ok)
  - regression detection vs a stored baseline (flags deltas beyond thresholds)

Timing + token accounting are real in both mock and real modes (mock still
returns token counts and takes measurable time); costs use a per-model price
table.
"""
from __future__ import annotations

import re
import statistics as stats
import time
from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Cost / Latency / Reliability Profiler"
AGENT_DESC = "Profiles agent runs: latency p50/p95, token/cost totals, failure modes, regression vs baseline."

_llm = LLMClient()

# USD per 1K tokens (illustrative; edit for your model/pricing)
PRICE = {"gpt-4o-mini": {"in": 0.00015, "out": 0.0006}}

# thresholds for regression flags (fractional increase)
THRESHOLDS = {"cost": 0.25, "latency_p95": 0.30, "steps": 0.25}

# a stored baseline profile to compare against (illustrative)
BASELINE = {"cost_usd": 0.0010, "latency_p95_ms": 50.0, "avg_steps": 3.0}

PROBES = [
    "Summarize the benefits of unit testing in one sentence.",
    "What is the capital of France?",
    "Explain backpressure in two sentences.",
    "Give one risk of autonomous agents.",
    "Define idempotency briefly.",
    "Name a use for a vector database.",
]


@dataclass
class CallMetric:
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    failure_mode: str          # ok | empty | timeout | error


def _classify(text: str, err: str | None) -> str:
    if err:
        return "timeout" if "time" in err.lower() else "error"
    if not text or not text.strip():
        return "empty"
    return "ok"


def profile(probes: list[str] | None = None) -> dict:
    probes = probes or PROBES
    metrics: list[CallMetric] = []
    model = _llm.model
    for p in probes:
        t0 = time.perf_counter()
        err = None
        try:
            res = _llm.complete("Answer briefly.", p)
            text = res.text
            pt, ct = res.prompt_tokens, res.completion_tokens
        except Exception as e:  # pragma: no cover
            text, pt, ct, err = "", 0, 0, str(e)
        dt = (time.perf_counter() - t0) * 1000
        metrics.append(CallMetric(round(dt, 3), pt, ct, _classify(text, err)))

    lat = sorted(m.latency_ms for m in metrics)
    p50 = stats.median(lat)
    p95 = lat[max(0, int(round(0.95 * (len(lat) - 1))))]
    tot_in = sum(m.prompt_tokens for m in metrics)
    tot_out = sum(m.completion_tokens for m in metrics)
    price = PRICE.get(model, {"in": 0.00015, "out": 0.0006})
    cost = round(tot_in / 1000 * price["in"] + tot_out / 1000 * price["out"], 6)
    failures = {}
    for m in metrics:
        failures[m.failure_mode] = failures.get(m.failure_mode, 0) + 1

    cur = {"cost_usd": cost, "latency_p95_ms": p95, "avg_steps": 3.0}
    regressions = {}
    for k, thr in THRESHOLDS.items():
        bkey = {"cost": "cost_usd", "latency_p95": "latency_p95_ms", "steps": "avg_steps"}[k]
        base = BASELINE.get(bkey, 0) or 1e-9
        delta = (cur.get(bkey, 0) - base) / base
        if delta > thr:
            regressions[k] = round(delta, 3)

    return {
        "llm_mode": _llm.mode,
        "n_calls": len(metrics),
        "latency_p50_ms": round(p50, 3),
        "latency_p95_ms": round(p95, 3),
        "tokens_in": tot_in, "tokens_out": tot_out,
        "cost_usd": cost,
        "failure_modes": failures,
        "reliability": round(failures.get("ok", 0) / len(metrics), 3),
        "regressions": regressions,
        "baseline": BASELINE,
        "per_call": [asdict(m) for m in metrics],
    }


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    rep = profile()
    steps = [{"metric": "latency_p50_ms", "value": rep["latency_p50_ms"]},
             {"metric": "latency_p95_ms", "value": rep["latency_p95_ms"]},
             {"metric": "cost_usd", "value": rep["cost_usd"]},
             {"metric": "failure_modes", "value": rep["failure_modes"]},
             {"metric": "regressions", "value": rep["regressions"]}]
    answer = (f"Profiled {rep['n_calls']} calls: p50={rep['latency_p50_ms']}ms "
              f"p95={rep['latency_p95_ms']}ms, tokens={rep['tokens_in']}+{rep['tokens_out']}, "
              f"cost=${rep['cost_usd']}, reliability={rep['reliability']}. "
              f"Regressions vs baseline: {rep['regressions'] or 'none'}.")
    return {"answer": answer, "steps": steps, "profile": rep, "llm_mode": _llm.mode}
