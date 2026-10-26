"""Span tracer + cost table for the capstone (from Project 46, trimmed)."""
import time
from dataclasses import dataclass, field

import anthropic

PRICES = {  # $ per 1M tokens (input, output)
    "claude-opus-5-5": (4.0, 20.0),
    "claude-haiku-5-5": (0.10, 0.50),
}

_client = anthropic.Anthropic()


@dataclass
class Tracer:
    spans: list[dict] = field(default_factory=list)

    def call(self, node: str, model: str, system: str, user: str,
             max_tokens: int = 500, **kwargs) -> str:
        t0 = time.time()
        resp = _client.messages.create(
            model=model, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": user}], **kwargs)
        u = resp.usage
        pin, pout = PRICES.get(model, (0, 0))
        self.spans.append({
            "node": node, "model": model,
            "latency_s": round(time.time() - t0, 2),
            "in": u.input_tokens, "out": u.output_tokens,
            "cost": u.input_tokens / 1e6 * pin + u.output_tokens / 1e6 * pout,
        })
        return "".join(b.text for b in resp.content if b.type == "text")
