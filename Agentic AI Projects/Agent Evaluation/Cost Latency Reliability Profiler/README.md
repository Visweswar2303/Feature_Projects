# Cost / Latency / Reliability Profiler

> **Category:** Agent Evaluation
> **Project #47** · Catalogue slug: `agent-profiler`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **profiler** that measures the operational characteristics of an agent run: **token/dollar
cost, per-step and tool latency, step count, and failure modes**. Where #44/#45/#46 measure *quality*,
this measures *efficiency and reliability* — and detects **regressions** across agent/prompt/model
versions so you don't silently ship something slower, pricier, or flakier.

### 1.2 Problem it solves
- Agents can be correct but unusably slow or expensive; teams need visibility into cost/latency.
- Version changes can regress performance invisibly without a profiler + baseline comparison.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Accurate accounting | token/cost/latency per step + total |
| Failure taxonomy | classify + count failure modes |
| Regression detection | flag cost/latency/reliability regressions vs baseline |
| Low overhead | instrumentation adds negligible cost |

### 1.4 Main features & use cases
- Instrumented runs: capture tokens, cost, latency, step count per run/step/tool.
- Failure-mode classification (timeout, tool error, loop, parse fail, refusal).
- Aggregate profiles (p50/p95, cost distribution) + outlier detection.
- Baseline comparison + regression gate for CI.

Use cases: cost/latency optimization, capacity planning, CI performance gates, SLO monitoring.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Instrument runs: tokens, cost, latency, steps per unit. |
| F2 | Classify + count failure modes. |
| F3 | Aggregate distributions (p50/p95, cost). |
| F4 | Compare against a stored baseline. |
| F5 | Flag regressions beyond thresholds. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Accuracy | correct token/cost accounting per model pricing. |
| N2 | Low overhead | instrumentation lightweight. |
| N3 | Reproducibility | stable profiles under fixed conditions. |
| N4 | Observability | per-step breakdowns available. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    RUN[Instrumented agent run] --> CAP[Capture tokens/cost/latency/steps]
    RUN --> FAIL[Classify failures]
    CAP --> AGG[Aggregate: p50/p95, cost dist]
    FAIL --> AGG
    AGG --> BASE[(Baseline)]
    AGG --> CMP[Compare vs baseline]
    BASE -. prior profile .-> CMP
    CMP --> GATE{Regression?}
    GATE -->|yes| ALERT[Flag + fail gate]
    GATE -->|no| OK[Pass]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Instrumenter` | Capture per-step metrics. | run | metrics |
| `CostModel` | Tokens → dollars per pricing. | tokens, model | cost |
| `FailureClassifier` | Label failure modes. | run outcome | failure type |
| `Aggregator` | Distributions + outliers. | metrics | profile |
| `BaselineStore` | Hold prior profiles. | profiles | baseline |
| `RegressionGate` | Compare + threshold. | profile, baseline | pass/fail |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Instrumentation | OTel spans / callbacks (#48) | per-step capture |
| Pricing | model price table | cost accounting |
| Stats | percentiles, outlier detection | profiles |
| Store | metrics DB | baselines + history |

---

## 6. State & Data Schema
```python
@dataclass
class RunProfile:
    run_id: str
    total_tokens: int
    cost_usd: float
    total_latency_ms: int
    steps: int
    per_step: list[dict]     # {tool, tokens, latency_ms}
    failure_mode: str | None

@dataclass
class AggregateProfile:
    cost_p50: float; cost_p95: float
    latency_p50: int; latency_p95: int
    steps_mean: float
    success_rate: float
    failure_counts: dict[str, int]
```

---

## 7. Tool / API Documentation
```
profile(agent, dataset) -> AggregateProfile
compare(profile, baseline, thresholds) -> {regressions, pass}
set_baseline(profile)
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *profiling mechanics in place of a reasoning loop*

### 8.1 Instrumentation
Each model call and tool call is wrapped to record tokens (prompt/completion), latency, and derived
cost; the run records total steps and the per-step breakdown. Instrumentation hooks into the tracing
layer (#48) so it's low-overhead and consistent.

### 8.2 Failure taxonomy
Every non-success run is classified: `timeout`, `tool_error`, `loop/oscillation`, `parse_fail`,
`refusal`, `budget_exceeded`. Counts per mode reveal *why* an agent is unreliable, not just that it is.

### 8.3 Regression detection
Aggregate profile is compared against a stored baseline; cost/latency/step/reliability deltas beyond
thresholds are flagged. Used as a **CI gate** so a PR that doubles cost or p95 latency fails.

### 8.4 Shape of a profile (concrete)
```
cost_p50 $0.012, p95 $0.04 ; latency p95 6.2s ; steps_mean 5.1 ; success 0.93
failures: {tool_error: 4, timeout: 2}
vs baseline: cost +35% -> REGRESSION flagged
```

### 8.5 Tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| regression thresholds | cost/latency/steps % | sensitivity |
| outlier rule | > p99 or k·IQR | spot anomalies |
| sample size | sufficient | stable percentiles |

---

## 9. Guardrails Internals  *(expanded)*
- **Threshold/alert guard:** regressions beyond configured deltas fail the gate / alert — prevents
  silently shipping slower/pricier/flakier agents.
- **Outlier detection:** flag pathological runs (runaway loops, a single huge-cost call) separately so
  they don't distort or hide in the aggregate.
- **Cost-accounting integrity:** pricing table versioned per model; token counts validated so cost
  numbers are trustworthy.
- **Failure-mode completeness:** every failure maps to a known mode (unknown → investigate), so
  reliability isn't overstated.
- **Low-overhead invariant:** instrumentation must not materially change the metrics it measures.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant D as Dataset
    participant A as Agent (instrumented)
    participant P as Profiler
    participant B as Baseline
    D->>A: tasks
    A-->>P: per-step metrics + outcomes
    P->>P: aggregate + classify failures
    P->>B: compare
    B-->>P: deltas
    P-->>D: profile + regression verdict
```

---

## 11. Installation & Configuration
- **Deps:** tracing (#48), pricing table, stats, metrics store, `pytest`.
- **Env:** `PRICING_TABLE`, `REGRESSION_THRESHOLDS`, `BASELINE_ID`.

---

## 12. Execution & Deployment
- Run alongside #45 in CI; store historical profiles; dashboard trends; gate releases on regressions.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Token→cost | matches pricing |
| T2 | Unit | Failure classification | correct mode |
| T3 | Integration | Profile a run | accurate per-step metrics |
| T4 | Integration | Cost regression vs baseline | flagged, gate fails |
| T5 | Integration | Runaway-loop run | outlier flagged |
| T6 | Rigor | Overhead check | instrumentation negligible |

---

## 14. Results, Limitations, Improvements
- **Results:** full visibility into agent cost/latency/reliability + automatic regression gating.
- **Limitations:** pricing drift; percentile stability needs volume; failure taxonomy maintenance.
- **Improvements:** cost-optimization suggestions; per-tool bottleneck analysis; tie to routing (semantic cache/cascade) and #48 dashboards.

---

## 15. Conclusion & References
The profiler is the operational counterpart to quality eval: it measures cost, latency, and
reliability and gates regressions so agents stay shippable. **References:** LLM observability
(LangSmith/LangFuse), performance regression testing, SLOs; sibling **#45** (benchmark), **#48** (tracing), **#07** (failures).
