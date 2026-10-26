# Goal-Pursuing Monitor Agent — Research Notes

> Project #37 · Category: Autonomous & Long-Horizon
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
"Watch X, act when condition Z holds." The difficulty is not detecting a breach — it's acting
**decisively without flapping**. A naive threshold monitor on a noisy signal oscillates: it fires an
action, the metric dips, it reverts, the metric rises, it fires again — thrashing the system. The
research goal is a monitor that is **sensitive to real sustained conditions but immune to noise**.

## 2. Method — observe→evaluate→act with hysteresis
The loop consumes a stream of samples `v_0, v_1, …`. Two bands implement **hysteresis** (borrowed
from control theory / Schmitt triggers):
- **Upper band** `θ_hi` (threshold): a breach requires `v > θ_hi` for `H` *consecutive* samples
  (`consec_breach ≥ H`) before any action — this debounce rejects transient spikes.
- **Lower band** `θ_lo < θ_hi` (clear threshold): the monitor only **re-arms** after `v < θ_lo` for
  `H` consecutive samples.

Additional guarantees:
- **Act-once**: after firing, the monitor disarms until it re-arms (no repeated firing on one breach).
- **Rate cap**: at most `rate_cap` actions over the window (bounds blast radius of a misfiring monitor).
- **Post-action verification + escalation**: the next sample is checked; if the action didn't resolve
  the breach, the action is marked `escalated` (hand to a human).

The LLM is used only to *phrase the corrective action* for fuzzy situations; the control logic
(hysteresis, caps) is deterministic and model-independent — a deliberate design choice so safety does
not hinge on model output.

## 3. Implementation
`app/agent.py::monitor(stream, threshold, hysteresis, clear_threshold, rate_cap) -> Trace`.
A structured trace records per-sample `consec_breach`, re-arm events, and each gated action with its
`verified_resolved`/`escalated` flags.

## 4. Evaluation
`app/eval.py` constructs three deterministic streams and asserts the stability guarantees:

| Metric | result |
|---|---|
| flapping_suppressed (oscillating stream → 0 actions) | True (0 actions) |
| sustained_acts_once (one sustained breach → 1 action) | True (1 action) |
| rate_capped (all-high stream → ≤ rate_cap) | True (1 ≤ 2) |

These are deterministic and hold regardless of LLM mode — the whole point is that the control
behavior is provable, not model-dependent.

## 5. Limitations
- Fixed thresholds; production monitors need learned/seasonal baselines (anomaly detection).
- Single scalar metric; multivariate conditions need a richer evaluator.
- Look-ahead verification uses the next sample as a proxy; real systems verify via a follow-up probe.

## 6. References
- Hysteresis / Schmitt trigger (control theory) — debounce for threshold crossings.
- SRE alerting best practices: "for N minutes" conditions, alert fatigue, and flapping suppression.
- Related: **#35** Background Daemon (event-triggered acting), **#39** HITL (escalation target),
  **#43** Audit-Trail (logging monitor decisions).
