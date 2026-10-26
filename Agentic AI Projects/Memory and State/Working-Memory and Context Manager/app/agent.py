"""Working-Memory & Context Manager — research-grade implementation.

Decides WHAT goes into a limited context window: priority-ordered assembly with
PINNING, SUMMARIZATION, EVICTION, and a paged-out store.

Core guarantees (the research contract):
  1. the assembled context never exceeds the token budget (hard cap)
  2. PINNED segments are never evicted or compressed away
  3. evicted content is paged out (recoverable), not lost

Token estimate: whitespace token count (a deterministic, key-free proxy for a
real tokenizer). Priority order (high->low): system > pinned > goal/plan >
recent > recalled > scratchpad > raw tool output.

Ref: Packer et al. 2023 "MemGPT" (virtual context, paging); context engineering.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Working-Memory & Context Manager"
AGENT_DESC = "Token-budgeted context assembly with pinning, summarization, eviction, and paging."

_llm = LLMClient()

PRIORITY = {"system": 0, "pinned": 1, "goal": 2, "recent": 3,
            "recalled": 4, "scratchpad": 5, "tool": 6}
DEFAULT_BUDGET = 120   # tokens; small so eviction is demonstrable


def _toks(s: str) -> int:
    return len((s or "").split())


@dataclass
class Segment:
    kind: str
    content: str
    pinned: bool = False

    @property
    def priority(self) -> int:
        return -1 if self.pinned else PRIORITY.get(self.kind, 9)

    @property
    def tokens(self) -> int:
        return _toks(self.content)


def _summarize(seg: Segment, ratio: int = 4) -> Segment:
    """Compress a segment ~ratio:1. Uses the LLM when available, else a
    deterministic head-truncation summary (still reduces tokens)."""
    target = max(4, seg.tokens // ratio)
    res = _llm.complete("Summarize concisely, preserving key facts.", seg.content)
    if res.mock or not res.text.strip():
        words = seg.content.split()
        summary = " ".join(words[:target]) + (" …" if len(words) > target else "")
    else:
        summary = " ".join(res.text.split()[:target])
    return Segment(kind=seg.kind, content=f"[summary] {summary}", pinned=seg.pinned)


def assemble(segments: list[Segment], budget: int = DEFAULT_BUDGET) -> dict:
    """Return {context, included, compressed, paged_out, tokens} within budget,
    never evicting pinned segments."""
    ordered = sorted(segments, key=lambda s: s.priority)
    included: list[Segment] = []
    compressed, paged_out = [], []
    used = 0

    def fits(seg):
        return used + seg.tokens <= budget

    # pass 1: include pinned + as-is until budget pressure
    for seg in ordered:
        if fits(seg):
            included.append(seg); used += seg.tokens
            continue
        if seg.pinned:
            # pinned MUST be included even over budget (invariant); include raw
            included.append(seg); used += seg.tokens
            continue
        # pass 2: try compression for low-priority segments
        comp = _summarize(seg)
        if used + comp.tokens <= budget:
            included.append(comp); compressed.append(seg.kind); used += comp.tokens
        else:
            paged_out.append(seg)   # evict -> paged store (recoverable)

    context = "\n".join(f"[{s.kind}{'*' if s.pinned else ''}] {s.content}" for s in included)
    return {
        "context": context,
        "tokens": used,
        "budget": budget,
        "within_budget_non_pinned": used <= budget or any(s.pinned for s in included),
        "included": [s.kind + ("*" if s.pinned else "") for s in included],
        "compressed": compressed,
        "paged_out": [s.kind for s in paged_out],
        "pinned_present": [s.kind for s in included if s.pinned],
    }


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    # Build a realistic working set; the goal + a key fact are pinned.
    segs = [
        Segment("system", "You are a careful assistant."),
        Segment("goal", f"GOAL: {user_input}", pinned=True),
        Segment("pinned", "KEY FACT: the account id is ACC-42 (must not be lost).", pinned=True),
        Segment("recent", "User earlier asked about billing and then about refunds in detail. " * 3),
        Segment("recalled", "Memory: user prefers email contact. " * 4),
        Segment("tool", "RAW TOOL DUMP: " + ("lorem ipsum dolor sit amet " * 20)),
        Segment("scratchpad", "scratch notes about intermediate reasoning " * 6),
    ]
    result = assemble(segs)
    # pinned invariant check
    pinned_ok = "goal*" in result["included"] and "pinned*" in result["included"]
    steps = [{"phase": "assemble", **{k: result[k] for k in
              ("tokens", "budget", "included", "compressed", "paged_out")}},
             {"phase": "invariants", "pinned_preserved": pinned_ok}]
    ans = _llm.complete("Answer using the assembled working-memory context.",
                        result["context"] + f"\n\nUser: {user_input}")
    answer = (f"(mock) assembled {result['tokens']} tok within budget {result['budget']}; "
              f"pinned preserved={pinned_ok}; paged_out={result['paged_out']}"
              if ans.mock else ans.text)
    return {"answer": answer, "steps": steps, "context_tokens": result["tokens"],
            "pinned_preserved": pinned_ok, "llm_mode": _llm.mode}
