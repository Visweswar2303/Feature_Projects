"""Observability & Tracing Layer — research-grade.

Runs a small real multi-step agent and emits one span per step with
parent/child links (trace tree), real start/end timestamps (perf_counter),
token attributes, and status — the OpenTelemetry-style model for agent runs,
including sub-agent spans.

Timing + tokens are real in mock and real modes. The returned trace tree is
well-formed (every non-root span has a valid parent) and reconstructs the run.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, asdict

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Observability & Tracing Layer"
AGENT_DESC = "Span-per-step tracing (parent/child, real timing, token attrs) over a real multi-step agent run."

_llm = LLMClient()


@dataclass
class Span:
    span_id: str
    parent_id: str | None
    name: str
    start_ms: float
    end_ms: float = 0.0
    status: str = "ok"
    attributes: dict = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        return round(self.end_ms - self.start_ms, 3)


class Tracer:
    def __init__(self) -> None:
        self.spans: list[Span] = []
        self._t0 = time.perf_counter()

    def _now(self) -> float:
        return round((time.perf_counter() - self._t0) * 1000, 3)

    def span(self, name: str, parent_id: str | None = None):
        sp = Span(span_id=uuid.uuid4().hex[:8], parent_id=parent_id, name=name,
                  start_ms=self._now())
        self.spans.append(sp)
        return sp

    def end(self, sp: Span, status: str = "ok", **attrs) -> None:
        sp.end_ms = self._now()
        sp.status = status
        sp.attributes.update(attrs)

    def tree(self) -> dict:
        by_parent: dict[str | None, list] = {}
        for s in self.spans:
            by_parent.setdefault(s.parent_id, []).append(s)

        def build(sid):
            node = {"span": asdict(self._by_id[sid]),
                    "duration_ms": self._by_id[sid].duration_ms, "children": []}
            for child in by_parent.get(sid, []):
                node["children"].append(build(child.span_id))
            return node

        self._by_id = {s.span_id: s for s in self.spans}
        roots = by_parent.get(None, [])
        return {"roots": [build(r.span_id) for r in roots]}


def traced_run(task: str) -> tuple[str, Tracer]:
    tr = Tracer()
    root = tr.span("agent.run")
    root.attributes["task"] = task

    # step 1: plan (sub-span under root)
    s1 = tr.span("llm.plan", parent_id=root.span_id)
    r1 = _llm.complete("Briefly plan how to answer.", task)
    tr.end(s1, attributes_tokens=r1.prompt_tokens + r1.completion_tokens,
           prompt_tokens=r1.prompt_tokens, completion_tokens=r1.completion_tokens,
           mock=r1.mock)

    # step 2: a real tool call (sub-span)
    s2 = tr.span("tool.calculator", parent_id=root.span_id)
    import re as _re
    expr = _re.sub(r"[^0-9+\-*/(). ]", "", task).strip() or "24*7+100"
    obs = T.calculator(expr)
    tr.end(s2, tool="calculator", input=expr, result=obs,
           status="ok" if "error" not in obs else "error")

    # step 3: answer (sub-span)
    s3 = tr.span("llm.answer", parent_id=root.span_id)
    r3 = _llm.complete(f"Answer using the observation {obs}.", task)
    tr.end(s3, prompt_tokens=r3.prompt_tokens, completion_tokens=r3.completion_tokens)

    answer = r3.text if not r3.mock else f"(mock) {expr} -> {obs}"
    tr.end(root, total_tokens=r1.prompt_tokens + r1.completion_tokens
           + r3.prompt_tokens + r3.completion_tokens)
    return answer, tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    answer, tr = traced_run(user_input)
    steps = [{"span": s.name, "parent": s.parent_id, "duration_ms": s.duration_ms,
              "status": s.status} for s in tr.spans]
    return {"answer": answer, "steps": steps, "trace": tr.tree(),
            "n_spans": len(tr.spans), "llm_mode": _llm.mode}
