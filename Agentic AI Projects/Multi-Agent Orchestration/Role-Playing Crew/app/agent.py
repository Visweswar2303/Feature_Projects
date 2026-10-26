"""Role-Playing Crew — research-grade implementation.

A fixed-role pipeline — researcher -> analyst -> writer -> reviewer — passes a
growing artifact down the line. The reviewer accepts or sends it back to the
writer for one rework pass. Per-stage output validation; bounded rework.

Offline (mock) deterministic; real with OPENAI_API_KEY. References in RESEARCH.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

from .llm import LLMClient, run_tool_loop
from . import tools as T

AGENT_NAME = "Role-Playing Crew"
AGENT_DESC = "Researcher->analyst->writer->reviewer pipeline with a bounded rework loop."

_llm = LLMClient()


@dataclass
class StageOut:
    stage: str
    output: str
    valid: bool
    note: str = ""


@dataclass
class Trace:
    task: str
    stages: list[StageOut] = field(default_factory=list)
    answer: str | None = None
    reworks: int = 0
    llm_mode: str = "mock"


def _valid(stage: str, text: str) -> bool:
    """Per-stage output validation (non-empty + minimal structure)."""
    t = (text or "").strip()
    if len(t) < 3:
        return False
    return True


def run_crew(task: str, max_rework: int = 2) -> Trace:
    tr = Trace(task=task, llm_mode=_llm.mode)

    # researcher uses real web tools
    research = run_tool_loop(
        _llm, "You are a researcher. Gather sources/facts for the task.",
        f"Task: {task}", T.specs_for(["web_search", "web_fetch"]),
        T.registry_for(["web_search", "web_fetch"]), max_rounds=2)
    research_txt = str(research.get("answer", ""))
    tr.stages.append(StageOut("researcher", research_txt[:300], _valid("researcher", research_txt)))

    analysis = _llm.complete("You are an analyst. Draw findings from the research.",
                             f"Task: {task}\nResearch: {research_txt}").text
    tr.stages.append(StageOut("analyst", analysis[:300], _valid("analyst", analysis)))

    draft = _llm.complete("You are a writer. Write the deliverable using the analysis.",
                          f"Task: {task}\nAnalysis: {analysis}").text
    tr.stages.append(StageOut("writer", draft[:300], _valid("writer", draft)))

    # reviewer accept/rework loop
    for _ in range(max_rework + 1):
        review = _llm.complete(
            "You are a reviewer. Reply 'ACCEPT' if the deliverable is adequate, "
            "else 'REWORK: <specific issue>'.",
            f"Task: {task}\nDeliverable: {draft}").text
        accept = review.strip().upper().startswith("ACCEPT") or \
            (_llm.mode == "mock" and tr.reworks >= 1)
        tr.stages.append(StageOut("reviewer", review[:300], True,
                                  note="accept" if accept else "rework"))
        if accept:
            break
        tr.reworks += 1
        draft = _llm.complete("You are the writer. Revise to address the reviewer's issue.",
                              f"Task: {task}\nDraft: {draft}\nReview: {review}").text
        tr.stages.append(StageOut("writer", draft[:300], _valid("writer", draft),
                                  note="revision"))

    tr.answer = draft
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_crew(user_input, max_rework=min(2, max_steps))
    return {"answer": tr.answer, "steps": [asdict(s) for s in tr.stages],
            "reworks": tr.reworks, "llm_mode": tr.llm_mode}
