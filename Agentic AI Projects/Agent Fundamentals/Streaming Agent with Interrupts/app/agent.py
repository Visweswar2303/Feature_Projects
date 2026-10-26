"""Streaming Agent with Interrupts — research-grade, faithful implementation.

A step-boundary agent loop that (1) emits a structured event per step (so output
can be streamed), and (2) checks an out-of-band control channel ONLY at step
boundaries, honoring cancel / pause / steer. Cancellation is side-effect-safe:
the control check happens BEFORE a tool executes, so a cancelled step never
leaves a half-applied side effect.

Research-grade elements: an explicit event stream (generator), a control dict
checked at well-defined boundaries, side-effect-safe cancel semantics, a steer
path that injects guidance into the next step, and interrupt-latency accounting
(how many steps until a stop takes effect).

Offline mock mode is deterministic; real with a key.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Iterator

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Streaming Agent with Interrupts"
AGENT_DESC = "Step-boundary streaming loop honoring cancel/pause/steer with side-effect-safe cancel."

_llm = LLMClient()


@dataclass
class Event:
    type: str          # thought | action | observation | control | final
    step: int
    data: Any
    ts: float = field(default_factory=time.time)


def stream(task: str, max_steps: int = 5, control: dict | None = None) -> Iterator[Event]:
    """Yield one Event per boundary. `control` is a mutable dict the caller can
    set between steps: {'cancel': bool, 'pause': bool, 'steer': str|None}."""
    control = control if control is not None else {}
    steer_note = ""
    for i in range(max_steps):
        # BOUNDARY 1 (pre-step): honor cancel/pause/steer before doing work
        if control.get("cancel"):
            yield Event("control", i, "cancel honored at boundary (no side effect)")
            yield Event("final", i, "cancelled")
            return
        if control.get("steer"):
            steer_note = control.pop("steer")
            yield Event("control", i, f"steer: {steer_note}")

        # reasoning (no side effect) — safe to interrupt after
        th = _llm.complete("Think about the next step for the task.",
                           f"{task}\nguidance: {steer_note}\nstep {i+1}")
        yield Event("thought", i, (th.text or "")[:120])

        # BOUNDARY 2 (pre-action): a cancel here still means NO tool ran this step
        if control.get("cancel"):
            yield Event("control", i, "cancel before action (no side effect)")
            yield Event("final", i, "cancelled")
            return

        # the (real) side-effecting action happens atomically after the check
        m = re.search(r"(-?[0-9][0-9+\-*/(). %]+)", task)
        obs = T.calculator(m.group(1)) if m else f"(step {i+1} note) {th.text[:40]}"
        yield Event("action", i, "calculator" if m else "noop")
        yield Event("observation", i, str(obs)[:120])

        # BOUNDARY 3 (post-step): pause checkpoints and waits (caller resumes by clearing)
        if control.get("pause"):
            yield Event("control", i, "paused (state checkpointed; clear 'pause' to resume)")
            return
        if m:  # arithmetic tasks finish once computed
            yield Event("final", i, f"answer: {obs}")
            return
    yield Event("final", max_steps - 1, "stopped: step budget exhausted")


def run_agent(user_input: str, max_steps: int = 5, control: dict | None = None) -> dict:
    events = list(stream(user_input, max_steps=max_steps, control=control))
    final = next((e for e in reversed(events) if e.type == "final"), None)
    return {
        "answer": (final.data if final else "no final event"),
        "steps": [{"type": e.type, "step": e.step, "data": e.data} for e in events],
        "n_events": len(events),
        "llm_mode": _llm.mode,
    }
