"""Swarm / Handoff multi-agent system — research-grade implementation.

Decentralized peer agents (triage, billing, tech) each decide to HANDLE the
current turn or HANDOFF to a more suitable peer, carrying shared conversation
state. No central supervisor — routing is emergent.

Guardrails: handoff cap, ping-pong (A->B->A) detection, single-owner invariant,
scoped shared context.

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

from .llm import LLMClient

AGENT_NAME = "Swarm / Handoff Agents"
AGENT_DESC = "Peer agents hand off control to each other; no central supervisor."

_llm = LLMClient()

# peer -> (persona, keywords that signal this peer should own the turn)
PEERS = {
    "triage": ("You triage requests and route to billing or tech.",
               ["hello", "help", "issue", "problem"]),
    "billing": ("You handle billing, refunds, and charges.",
                ["refund", "charge", "invoice", "payment", "bill"]),
    "tech": ("You handle technical problems, crashes, and bugs.",
             ["crash", "bug", "error", "broken", "install"]),
}
ENTRY = "triage"


@dataclass
class HandoffStep:
    turn: int
    owner: str
    action: str       # handle | handoff
    to: str = ""
    content: str = ""


@dataclass
class Trace:
    task: str
    steps: list[HandoffStep] = field(default_factory=list)
    chain: list[str] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    llm_mode: str = "mock"


def _decide(owner: str, task: str) -> tuple[str, str]:
    """Owner decides handle-or-handoff. Returns ('handle', text) or ('handoff', peer).
    Mock: keyword routing from triage; specialists handle."""
    persona = PEERS[owner][0]
    res = _llm.complete(
        f"{persona} If you are the right agent, reply 'HANDLE: <answer>'. "
        f"Otherwise reply 'HANDOFF: <one of {list(PEERS)}>'.",
        f"Request: {task}")
    text = res.text or ""
    if not res.mock:
        up = text.strip()
        if up.upper().startswith("HANDOFF"):
            for p in PEERS:
                if p in up.lower():
                    return "handoff", p
            return "handle", text
        return "handle", text.split(":", 1)[-1].strip() if ":" in text else text
    # deterministic mock routing: triage inspects keywords; specialists handle
    if owner == "triage":
        low = task.lower()
        for p, (_, kws) in PEERS.items():
            if p != "triage" and any(k in low for k in kws):
                return "handoff", p
        return "handle", f"(triage) Handled general request: {task}"
    return "handle", f"({owner}) Resolved: {task}"


def run_swarm(task: str, max_handoffs: int = 6) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)
    owner = ENTRY
    tr.chain.append(owner)
    recent: list[tuple[str, str]] = []

    for turn in range(max_handoffs):
        action, payload = _decide(owner, task)
        if action == "handle":
            tr.steps.append(HandoffStep(turn, owner, "handle", content=payload[:400]))
            tr.answer = payload
            tr.stopped_reason = "resolved"
            return tr
        # handoff
        target = payload
        # ping-pong guard: A->B->A->B
        recent.append((owner, target))
        if recent.count((owner, target)) > 1 or recent.count((target, owner)) > 1:
            tr.steps.append(HandoffStep(turn, owner, "handoff", to=target,
                                        content="ping-pong guard: forcing resolution"))
            tr.answer = _llm.complete(f"{PEERS[owner][0]} Resolve directly.", task).text
            tr.stopped_reason = "pingpong_guard"
            return tr
        tr.steps.append(HandoffStep(turn, owner, "handoff", to=target))
        owner = target            # single-owner invariant: exactly one holder
        tr.chain.append(owner)

    tr.answer = _llm.complete(f"{PEERS[owner][0]} Resolve directly.", task).text
    tr.stopped_reason = "max_handoffs"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_swarm(user_input, max_handoffs=max_steps)
    return {"answer": tr.answer, "steps": [asdict(s) for s in tr.steps],
            "handoff_chain": tr.chain, "stopped_reason": tr.stopped_reason,
            "llm_mode": tr.llm_mode}
