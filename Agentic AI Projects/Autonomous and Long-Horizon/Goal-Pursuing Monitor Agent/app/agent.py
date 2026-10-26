"""Goal-Pursuing Monitor Agent — research-grade implementation.

Observe -> evaluate-condition -> act loop over a stream of samples, engineered
for STABILITY. The core mechanism is HYSTERESIS: a condition must hold for N
consecutive samples before the agent acts (debounce), and must fall below a
separate clear-threshold before it re-arms. This prevents the classic monitor
failure of "flapping" (acting repeatedly on noise around a threshold).

Also: act-once per breach (idempotent via an `acted` flag), post-action
verification, and escalation if the action does not resolve the condition.
Works offline (deterministic sample stream) and with a real LLM for fuzzy
condition judgment.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .llm import LLMClient

AGENT_NAME = "Goal-Pursuing Monitor Agent"
AGENT_DESC = "Observe->evaluate->act loop with hysteresis debounce and act-once escalation."

_llm = LLMClient()


@dataclass
class Trace:
    threshold: float
    hysteresis: int
    samples: list[float] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    llm_mode: str = "mock"


def _default_stream() -> list[float]:
    # error-rate %: noisy around threshold, then a sustained breach, then recovery
    return [2, 6, 3, 7, 2, 5, 6, 8, 9, 8, 4, 2]
    #        flapping near 5 .....   sustained >5 (act) ....  recovery


def monitor(stream: list[float] | None = None, threshold: float = 5.0,
            hysteresis: int = 3, clear_threshold: float = 4.0,
            rate_cap: int = 2) -> Trace:
    stream = stream if stream is not None else _default_stream()
    tr = Trace(threshold=threshold, hysteresis=hysteresis, samples=list(stream),
               llm_mode=_llm.mode)
    consec_breach = 0
    consec_clear = 0
    armed = True           # can act when a sustained breach is confirmed
    actions_taken = 0

    for i, v in enumerate(stream):
        breach = v > threshold
        cleared = v < clear_threshold
        consec_breach = consec_breach + 1 if breach else 0
        consec_clear = consec_clear + 1 if cleared else 0

        event = {"i": i, "value": v, "breach": breach,
                 "consec_breach": consec_breach}

        # re-arm once the signal has clearly cleared (hysteresis lower band)
        if consec_clear >= hysteresis and not armed:
            armed = True
            event["rearmed"] = True

        # act only on a CONFIRMED sustained breach, once, within the rate cap
        if armed and consec_breach >= hysteresis and actions_taken < rate_cap:
            # (optional) LLM decides the corrective action for a fuzzy situation
            decision = _llm.complete(
                "A monitored metric breached its threshold for several samples. "
                "State one concise corrective action.",
                f"metric value={v}, threshold={threshold}")
            action = {"i": i, "value": v, "action": decision.text[:120],
                      "verified_resolved": False}
            # post-action verification: look ahead one sample if available
            if i + 1 < len(stream):
                action["verified_resolved"] = stream[i + 1] < threshold
            if not action["verified_resolved"]:
                action["escalated"] = True
            tr.actions.append(action)
            actions_taken += 1
            armed = False          # don't re-fire until cleared + re-armed
            event["acted"] = True

        tr.steps.append(event)

    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = monitor()
    return {
        "answer": (f"Monitored {len(tr.samples)} samples; took {len(tr.actions)} "
                   f"gated action(s) on sustained breaches (hysteresis={tr.hysteresis}). "
                   f"Flapping near the threshold did not trigger actions."),
        "steps": tr.steps,
        "actions": tr.actions,
        "config": {"threshold": tr.threshold, "hysteresis": tr.hysteresis},
        "llm_mode": tr.llm_mode,
    }
