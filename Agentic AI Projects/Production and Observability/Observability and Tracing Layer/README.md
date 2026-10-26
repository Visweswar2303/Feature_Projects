# Observability & Tracing Layer

> **Category:** Production and Observability
> **Project #48** · Catalogue slug: `agent-observability`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build the **observability/tracing layer** for agents: capture a structured **span per step**
(thought, tool call, observation, state transition) across a run — and across multi-agent systems —
with latency, tokens, inputs/outputs, and errors. It's the production nervous system that makes
agents debuggable and monitorable (LangSmith / LangFuse / OpenTelemetry style).

### 1.2 Problem it solves
- Agents are multi-step and often multi-agent; without tracing, failures are impossible to diagnose.
- Teams need dashboards, alerting, and drill-down into *any* run in production.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Full trace | every step a span; nothing invisible |
| Low overhead | tracing cost negligible |
| Drill-down | inspect any run step-by-step |
| Multi-agent | spans linked across agents/sub-agents |

### 1.4 Main features & use cases
- Span-per-step tracing with parent/child links (run → agent → step → tool).
- Attributes: latency, tokens, model, inputs/outputs (redacted), status.
- Trace store + dashboards (throughput, latency, error rate, cost).
- Alerting on anomalies; sampling policy for volume.

Use cases: production monitoring, debugging, the capture backend for #43/#44/#47.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Emit a span per agent step/tool call. |
| F2 | Link spans into a trace tree (incl. sub-agents). |
| F3 | Attach attributes (latency/tokens/model/status). |
| F4 | Store + index traces for query/drill-down. |
| F5 | Dashboards + alerting on key metrics. |
| F6 | Sampling policy for high volume. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Low overhead | async export; minimal latency add. |
| N2 | Privacy | PII redaction in span payloads. |
| N3 | Scalability | high trace throughput. |
| N4 | Retention | configurable retention/sampling. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    AGENT[Agent steps / sub-agents] --> SPAN[Create spans - parent/child]
    SPAN --> ATTR[Attach attrs + redact PII]
    ATTR --> EXP[Async exporter]
    EXP --> STORE[(Trace store)]
    STORE --> DASH[Dashboards]
    STORE --> ALERT[Alerting]
    STORE --> DRILL[Per-run drill-down]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Tracer` | Create/link spans. | step events | spans |
| `AttrCollector` | Latency/tokens/model/status. | step | attributes |
| `Redactor` | PII masking in payloads. | span | clean span |
| `Exporter` | Async ship to store. | spans | stored traces |
| `TraceStore` | Index + query. | spans | traces |
| `Dashboards/Alerts` | Metrics + anomaly alerts. | traces | views/alerts |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Standard | OpenTelemetry | spans/traces |
| Backend | LangFuse / LangSmith / Jaeger / Tempo | store + UI |
| Metrics | Prometheus/Grafana | dashboards/alerts |
| Redaction | PII filters | privacy |

---

## 6. State & Data Schema
```python
@dataclass
class Span:
    trace_id: str
    span_id: str
    parent_id: str | None
    name: str                # agent/step/tool name
    start_ms: int; end_ms: int
    attributes: dict         # tokens, model, status, io (redacted)
    status: str              # ok | error
```

---

## 7. Tool / API Documentation
```
start_span(name, parent) -> span ; end_span(span, attrs)
get_trace(trace_id) -> span tree
query(filters) -> traces
```
(Prefer OTel SDK conventions.)

---

## 8. Agent-Loop Internals  *(expanded)*  — *tracing mechanics in place of a reasoning loop*

### 8.1 Span-per-step
A run is a **trace**; each agent is a span; each step/tool call is a child span. Parent/child links
reconstruct the full tree — including sub-agents in multi-agent systems (#27–#33) — so you can see
exactly what happened and where time/tokens went.

### 8.2 Context propagation
Trace context propagates across agent boundaries (supervisor → worker, handoffs) so a multi-agent run
is one connected trace, not disconnected fragments.

### 8.3 Shape of a trace (concrete)
```
trace T1 (run)
 └ span supervisor
    ├ span worker:researcher
    │   └ span tool:web_search (320ms, 1.2k tok, ok)
    └ span worker:coder
        └ span tool:code_exec (error: timeout)
```

### 8.4 Tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| export | async/batched | low overhead |
| sampling | 100% (low vol) / head-sample (high vol) | cost control |
| retention | policy | storage/compliance |

---

## 9. Guardrails Internals  *(expanded)*
- **PII redaction:** span inputs/outputs masked per policy before export (traces are stored + widely viewed).
- **Trace-sampling policy:** at high volume, sample (preferably tail-sample errors/slow runs at 100%)
  to control cost without losing the interesting traces.
- **Retention limits:** enforce retention windows (storage + compliance).
- **Low-overhead invariant:** async/batched export so tracing doesn't distort latency it measures.
- **Access control:** traces may contain sensitive content → RBAC on the trace store.
- **No-gap capture:** pairs with audit (#43) — the *security* record is tamper-evident; the *ops* trace
  is for debugging/monitoring (complementary, both complete).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant T as Tracer
    participant X as Exporter
    participant S as Trace store
    loop each step
        A->>T: start/end span + attrs
        T->>T: redact PII
        T->>X: async export
        X->>S: store
    end
    note over S: dashboards, alerts, drill-down
```

---

## 11. Installation & Configuration
- **Deps:** OTel SDK, trace backend, metrics/dashboards, `pytest`.
- **Env:** `OTEL_EXPORTER`, `SAMPLING_POLICY`, `PII_REDACTION`, `RETENTION_DAYS`.

---

## 12. Execution & Deployment
- Instrument all agents via middleware; async export to backend; dashboards + alerting in prod;
  serve as capture source for #43/#44/#47.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Span attributes | tokens/latency/status captured |
| T2 | Integration | Multi-agent run | connected trace tree |
| T3 | Integration | Error step | span status=error, visible |
| T4 | Privacy | PII in payload | redacted in stored span |
| T5 | Perf | High volume | sampling holds, low overhead |
| T6 | Integration | Drill-down | reconstruct run step-by-step |

---

## 14. Results, Limitations, Improvements
- **Results:** full visibility into agent runs (incl. multi-agent), enabling debugging + monitoring.
- **Limitations:** storage cost; sampling loses some traces; redaction vs usefulness trade-off.
- **Improvements:** trace-based anomaly detection; auto-root-cause; unify with profiler (#47) + audit (#43).

---

## 15. Conclusion & References
Observability makes agents operable: a span per step, linked across agents, with low-overhead async
export — the backbone for debugging, monitoring, eval capture, and alerting. **References:**
OpenTelemetry, LangSmith, LangFuse; sibling **#43** (audit), **#44/#47** (eval/profiler), **#27–#33** (multi-agent).
