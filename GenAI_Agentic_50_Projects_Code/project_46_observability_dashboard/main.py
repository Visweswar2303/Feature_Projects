"""
Project 46 — Observability & cost/latency dashboard.

Instrument an agent end-to-end: per-run traces (spans), token/cost accounting,
latency, and a simple aggregated dashboard. Operate agents like real services.

Self-contained: we wrap every model call to record a span, price it with a model
cost table, and print an aggregated report. (In production you'd ship these spans
to LangFuse/LangSmith; env hook noted in the README.)

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys
import time
from dataclasses import dataclass, field

import anthropic
from dotenv import load_dotenv

# $ per 1M tokens (input, output). Keep in sync with current pricing.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class Tracer:
    spans: list[dict] = field(default_factory=list)

    def call(self, client, model: str, system: str, user: str, max_tokens=400) -> str:
        t0 = time.time()
        resp = client.messages.create(model=model, max_tokens=max_tokens,
                                       system=system,
                                       messages=[{"role": "user", "content": user}])
        latency = time.time() - t0
        in_tok, out_tok = resp.usage.input_tokens, resp.usage.output_tokens
        pin, pout = PRICES.get(model, (0, 0))
        cost = in_tok / 1e6 * pin + out_tok / 1e6 * pout
        self.spans.append({"model": model, "latency": latency,
                           "in": in_tok, "out": out_tok, "cost": cost})
        return "".join(b.text for b in resp.content if b.type == "text")

    def report(self):
        if not self.spans:
            print("no spans"); return
        total_cost = sum(s["cost"] for s in self.spans)
        total_lat = sum(s["latency"] for s in self.spans)
        lats = sorted(s["latency"] for s in self.spans)
        p95 = lats[int(len(lats) * 0.95) - 1] if len(lats) > 1 else lats[0]
        print("\n--- OBSERVABILITY DASHBOARD ---")
        print(f"   calls:        {len(self.spans)}")
        print(f"   total cost:   ${total_cost:.5f}")
        print(f"   total time:   {total_lat:.2f}s")
        print(f"   p95 latency:  {p95:.2f}s")
        by_model: dict[str, float] = {}
        for s in self.spans:
            by_model[s["model"]] = by_model.get(s["model"], 0) + s["cost"]
        print("   cost by model:")
        for m, c in by_model.items():
            print(f"     {m}: ${c:.5f}")
        # Alert thresholds — the start of real ops.
        if total_cost > 0.01:
            print("   ALERT: run cost exceeded $0.01 threshold")


def demo_agent(client, tracer: Tracer, topic: str) -> str:
    """A small multi-step agent, every call traced."""
    outline = tracer.call(client, "claude-haiku-5-5", "Give a 3-point outline.", topic)
    draft = tracer.call(client, "claude-opus-5-5", "Write a short piece from this outline.",
                        outline)
    polished = tracer.call(client, "claude-opus-5-5", "Polish this.", draft)
    return polished


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    tracer = Tracer()
    print("Instrumented agent run (every call traced for cost + latency).\n")
    out = demo_agent(client, tracer, "the importance of code review")
    print(out)
    tracer.report()
    print("\n(Ship spans to LangFuse/LangSmith in prod — set their env keys.)\n")


if __name__ == "__main__":
    main()
