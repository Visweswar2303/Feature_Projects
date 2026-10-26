# Cost / Latency / Reliability Profiler — Research Notes

> Project #47 · Category: Agent Evaluation
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
An agent can be correct yet unshippable — too slow, too expensive, or too flaky. Teams need
**operational** metrics (cost, latency, reliability) and automatic **regression detection** so a
change that doubles p95 latency or cost fails CI instead of shipping silently.

## 2. Method
Instrument each model call: wall-clock latency via `perf_counter`, prompt/completion tokens from the
`LLMResult`, and a **failure-mode** label `∈ {ok, empty, timeout, error}`. Aggregate:
- latency `p50 = median`, `p95 = order-statistic at ⌈0.95(n−1)⌉`,
- `cost = Σ(tokens_in/1000 · price_in + tokens_out/1000 · price_out)` from a per-model price table,
- `reliability = ok_calls / total_calls`.

**Regression gate**: for each tracked metric `m`, compute relative delta `δ_m = (cur_m − base_m)/base_m`
against a stored baseline; flag if `δ_m > threshold_m`. Used as a CI gate.

## 3. Implementation
`app/agent.py::profile(probes)` runs a fixed probe set, returns p50/p95, token totals, cost,
failure-mode histogram, reliability, and any regressions vs `BASELINE`. Timing and token accounting
are **real in mock mode too** (the mock client still returns token counts and the calls take
measurable time), so the profiler is meaningful without a key; costs use an illustrative price table.

## 4. Evaluation
`app/eval.py` (a) confirms a profile is produced with real timing/tokens and (b) **seeds a regression**
by tightening the baseline 10×, then asserts the regression is flagged.

| Check | Expected |
|---|---|
| profile_produced | True |
| seeded_regression_flagged | True |
| failure_modes includes `ok` | True |

## 5. Limitations
- Price table drifts with provider pricing — edit `PRICE`.
- p95 on a handful of probes is noisy; real profiling needs volume.
- Latency in mock mode reflects local overhead, not network/model time.

## 6. References
- LLM observability: LangSmith, LangFuse, OpenTelemetry GenAI semconv.
- Performance regression testing / SLOs (Google SRE book).
- Related: **#48** tracing (capture source), **#45** benchmark, **#07** error-recovery (failure modes).
