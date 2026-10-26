# Observability & Tracing Layer — Research Notes

> Project #48 · Category: Production and Observability
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Agent runs are multi-step and often multi-agent; without structured tracing, failures and latency/
cost hotspots are undiagnosable in production. We need a **span-per-step** trace with parent/child
structure, timing, tokens, and status — reconstructible after the fact.

## 2. Method
Model a run as a **trace tree** of spans. A span `= (span_id, parent_id, name, start, end, status,
attributes)`. The root span is `agent.run`; each step (plan / tool call / answer / sub-agent) is a
child span. Context propagation = passing the parent `span_id` into child spans, so the tree
reconstructs the causal structure (including sub-agents in multi-agent systems, #27–#33).

Attributes carry tokens (`prompt_tokens`, `completion_tokens`), tool `input`/`result`, and `status`.
Timing uses a monotonic clock (`perf_counter`) relative to run start.

## 3. Implementation
`app/agent.py`: a `Tracer` creating `Span`s with `span()`/`end()` and a `tree()` builder that groups
children by `parent_id`. `traced_run` executes a real 3-step agent (plan → real `calculator` tool →
answer), each step a child span of the root. Timing and token attributes are real in mock and real
modes; the tool call is genuinely executed.

## 4. Evaluation
`app/eval.py` asserts the trace is **well-formed**: exactly one root, every non-root span has a
parent present in the trace, `end ≥ start` for all spans, tokens recorded on LLM spans, and the tree
reconstructs every span.

| Check | Expected |
|---|---|
| single_root | True |
| valid_parent_links | True |
| timing_present | True |
| tree_reconstructs_all | True |

## 5. Limitations
- In-process tracer; production would export OTLP to a backend (Tempo/Jaeger/LangFuse) async.
- No sampling/PII redaction in this reference (design in README §9); add before prod.
- Span set is fixed for the demo run; a general tracer would wrap arbitrary agent loops.

## 6. References
- OpenTelemetry + GenAI semantic conventions; LangSmith; LangFuse.
- Related: **#43** audit trail (tamper-evident complement), **#47** profiler (consumes spans),
  **#27–#33** multi-agent (sub-agent spans).
