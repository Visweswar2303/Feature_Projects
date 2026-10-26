"""Scalable Agent Runtime — research-grade.

Serves many concurrent agent sessions on a REAL bounded worker pool
(concurrent.futures.ThreadPoolExecutor) with:
  - per-tenant fairness cap (no tenant exceeds its share of in-flight slots)
  - runaway-session kill (a session exceeding a step/time quota is terminated)
  - admission control + graceful drain (stop accepting, finish in-flight)

Concurrency, caps, and draining are real; the per-session "work" is a few
_llm.complete calls (deterministic in mock mode) plus a real tool call.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Scalable Agent Runtime"
AGENT_DESC = "Concurrent session serving on a bounded pool with per-tenant fairness, runaway kill, and graceful drain."

_llm = LLMClient()

MAX_WORKERS = 4
PER_TENANT_CAP = 2          # max concurrent in-flight sessions per tenant
STEP_QUOTA = 5              # a session exceeding this many steps is killed
TIME_QUOTA_S = 2.0


@dataclass
class SessionOutcome:
    session_id: str
    tenant: str
    status: str             # done | killed_runaway | rejected_fairness
    steps: int
    elapsed_ms: float


class Runtime:
    def __init__(self, max_workers=MAX_WORKERS, per_tenant_cap=PER_TENANT_CAP):
        self.max_workers = max_workers
        self.per_tenant_cap = per_tenant_cap
        self._inflight: dict[str, int] = {}
        self._lock = threading.Lock()
        self._draining = False

    def _acquire(self, tenant: str) -> bool:
        with self._lock:
            if self._draining:
                return False
            if self._inflight.get(tenant, 0) >= self.per_tenant_cap:
                return False
            self._inflight[tenant] = self._inflight.get(tenant, 0) + 1
            return True

    def _release(self, tenant: str) -> None:
        with self._lock:
            self._inflight[tenant] = max(0, self._inflight.get(tenant, 0) - 1)

    def _run_session(self, sid: str, tenant: str, steps_requested: int) -> SessionOutcome:
        if not self._acquire(tenant):
            return SessionOutcome(sid, tenant, "rejected_fairness", 0, 0.0)
        t0 = time.perf_counter()
        steps = 0
        status = "done"
        try:
            for i in range(steps_requested):
                steps += 1
                # runaway guards (step + wall-clock quota)
                if steps > STEP_QUOTA or (time.perf_counter() - t0) > TIME_QUOTA_S:
                    status = "killed_runaway"
                    break
                _llm.complete("work step", f"{sid} step {i}")
                if i == 0:
                    T.calculator("1+1")  # a real tool call per session
        finally:
            self._release(tenant)
        return SessionOutcome(sid, tenant, status, steps,
                              round((time.perf_counter() - t0) * 1000, 2))

    def serve(self, requests: list[tuple[str, str, int]]) -> list[SessionOutcome]:
        """requests: (session_id, tenant, steps_requested). Returns outcomes."""
        outcomes: list[SessionOutcome] = []
        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            futs = {ex.submit(self._run_session, sid, tn, st): sid
                    for sid, tn, st in requests}
            for f in as_completed(futs):
                outcomes.append(f.result())
        return outcomes

    def drain(self) -> None:
        with self._lock:
            self._draining = True


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    rt = Runtime()
    # tenant A floods (5 sessions) — fairness cap should reject some concurrently;
    # one session is a runaway (requests 99 steps -> killed by quota).
    requests = [
        ("A1", "A", 3), ("A2", "A", 3), ("A3", "A", 3), ("A4", "A", 3),
        ("B1", "B", 3),
        ("R1", "A", 99),  # runaway
    ]
    outcomes = rt.serve(requests)
    killed = [o for o in outcomes if o.status == "killed_runaway"]
    done = [o for o in outcomes if o.status == "done"]
    steps = [asdict(o) for o in outcomes]
    answer = (f"Served {len(outcomes)} sessions on a {rt.max_workers}-worker pool "
              f"(per-tenant cap {rt.per_tenant_cap}). done={len(done)}, "
              f"killed_runaway={len(killed)}. Runaway session capped at STEP_QUOTA steps.")
    return {"answer": answer, "steps": steps,
            "done": len(done), "killed_runaway": len(killed),
            "max_workers": rt.max_workers, "llm_mode": _llm.mode}
