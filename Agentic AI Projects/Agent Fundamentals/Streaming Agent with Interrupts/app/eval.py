"""Evaluation harness for the Streaming Agent with Interrupts.

Metrics (key-independent / structural):
  - cancel_stops            : setting cancel stops the run cleanly
  - cancel_no_side_effect   : a cancelled run emits NO 'action' event (no tool ran)
  - steer_applied           : a steer control produces a steer control event
  - interrupt_latency_steps : steps emitted before the stop takes effect
  - pause_then_resume        : pause stops, clearing it allows a fresh run

Run:  python -m app.eval  [--json]
These verify the interrupt semantics without a key.
"""
from __future__ import annotations

import argparse
import json

from .agent import stream, Event


def _cancel_before_action() -> dict:
    ctrl = {"cancel": True}
    events = list(stream("What is 2 + 2?", control=ctrl))
    actions = [e for e in events if e.type == "action"]
    finals = [e for e in events if e.type == "final"]
    # latency = index of first control/final boundary
    latency = next((k for k, e in enumerate(events) if e.type in ("control", "final")), len(events))
    return {
        "cancel_stops": bool(finals) and finals[-1].data == "cancelled",
        "cancel_no_side_effect": len(actions) == 0,
        "interrupt_latency_events": latency,
    }


def _steer() -> bool:
    ctrl = {"steer": "focus on arithmetic"}
    events = list(stream("What is 2 + 2?", control=ctrl))
    return any(e.type == "control" and "steer" in str(e.data) for e in events)


def _pause_then_resume() -> bool:
    ctrl = {"pause": True}
    paused = list(stream("tell me about dogs", control=ctrl))
    stopped_on_pause = any(e.type == "control" and "paused" in str(e.data) for e in paused)
    # resume: clear pause -> a fresh run completes to a final
    resumed = list(stream("tell me about dogs", control={}))
    completed = any(e.type == "final" for e in resumed)
    return stopped_on_pause and completed


def evaluate() -> dict:
    c = _cancel_before_action()
    return {
        **c,
        "steer_applied": _steer(),
        "pause_then_resume": _pause_then_resume(),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = evaluate()
    if a.json:
        print(json.dumps(rep, indent=2)); return
    print("Streaming/interrupt agent evaluation  [structural, key-independent]")
    for k in ("cancel_stops", "cancel_no_side_effect", "interrupt_latency_events",
              "steer_applied", "pause_then_resume"):
        print(f"  {k:26s}: {rep[k]}")


if __name__ == "__main__":
    main()
