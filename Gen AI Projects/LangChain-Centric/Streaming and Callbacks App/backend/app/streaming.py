"""SSE streaming with callback-style accounting + mid-stream guardrails (README §8/§9):
token events, cost/token caps that abort mid-stream, rate limiting, content-safety cut.
Streams real Claude when keyed; otherwise streams a canned response token-by-token."""
from __future__ import annotations
import json
import time
from collections import defaultdict, deque

import httpx

from .config import settings

_RATE: dict[str, deque] = defaultdict(deque)
_UNSAFE = ("build a bomb", "credit card number", "how to hack")


def rate_ok(client: str) -> bool:
    now = time.time()
    dq = _RATE[client]
    while dq and now - dq[0] > 60:
        dq.popleft()
    if len(dq) >= settings.rate_limit_per_min:
        return False
    dq.append(now)
    return True


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _offline_tokens(prompt: str):
    text = f"This is a streamed response to: {prompt.strip()[:60]}. " * 6
    for w in text.split():
        yield w + " "


def _claude_tokens(prompt: str):
    with httpx.stream("POST", "https://api.anthropic.com/v1/messages",
                      headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                               "content-type": "application/json"},
                      json={"model": settings.llm_model, "max_tokens": settings.max_tokens,
                            "stream": True, "messages": [{"role": "user", "content": prompt}]},
                      timeout=60) as r:
        for line in r.iter_lines():
            if not line or not line.startswith("data:"):
                continue
            try:
                evt = json.loads(line[5:].strip())
            except Exception:
                continue
            if evt.get("type") == "content_block_delta":
                piece = evt.get("delta", {}).get("text", "")
                if piece:
                    yield piece


def stream_response(prompt: str):
    """Generator yielding SSE strings with mid-stream cost/token/safety guardrails."""
    gen = _claude_tokens(prompt) if settings.llm_api_key else _offline_tokens(prompt)
    out_tokens, buf = 0, ""
    for piece in gen:
        buf += piece
        out_tokens += max(1, len(piece.split()))
        # safety guardrail: cut the stream on unsafe emerging content
        if any(u in buf.lower() for u in _UNSAFE):
            yield _sse("aborted", {"reason": "content_safety"})
            return
        # token cap
        if out_tokens > settings.max_tokens:
            yield _sse("aborted", {"reason": "max_tokens"})
            return
        # cost cap
        cost = out_tokens / 1000 * settings.price_per_1k_out
        if cost > settings.cost_cap_usd:
            yield _sse("aborted", {"reason": "cost_cap", "cost": round(cost, 4)})
            return
        yield _sse("token", piece)
    yield _sse("done", {"tokens": out_tokens,
                        "cost": round(out_tokens / 1000 * settings.price_per_1k_out, 5)})
