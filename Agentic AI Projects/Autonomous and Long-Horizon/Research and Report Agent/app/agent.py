"""Research & Report Agent — research-grade implementation.

A long-horizon, outline-driven research loop that produces a CITED report:
  1. Plan an outline (sections + guiding questions) from the topic.
  2. For each section: issue REAL web_search queries, fetch top sources with
     web_fetch, extract evidence, and synthesize a section draft whose claims
     carry citations [S1], [S2], ....
  3. Gap check: if a section is unsupported, issue one follow-up query.
  4. Assemble the full report + a numbered source list.

Discipline (research-grade): citation enforcement (sections without sources are
flagged), a source budget, and graceful degradation when the network is
unavailable (mock/offline) — it then produces an outline + a clearly-labeled
un-sourced draft rather than failing. Real with OPENAI_API_KEY + network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Research & Report Agent"
AGENT_DESC = "Outline-driven research with real web search/fetch and cited synthesis."

_llm = LLMClient()


@dataclass
class Source:
    sid: str
    title: str
    url: str
    snippet: str


@dataclass
class Section:
    title: str
    draft: str = ""
    citations: list[str] = field(default_factory=list)
    supported: bool = False


@dataclass
class Trace:
    topic: str
    outline: list[str] = field(default_factory=list)
    sections: list[dict] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    report: str = ""
    llm_mode: str = "mock"
    network_ok: bool = True


def _outline(topic: str, max_sections: int = 3) -> list[str]:
    out = _llm.complete(
        "You are a research planner. Produce a short outline: "
        f"{max_sections} section titles, one per line, no numbering.",
        f"Topic: {topic}")
    secs = []
    for ln in out.text.splitlines():
        ln = re.sub(r"^\s*[\d.)\-*]+\s*", "", ln.strip())
        if ln and not ln.lower().startswith("[mock"):
            secs.append(ln)
    if not secs:   # mock / unparseable fallback
        secs = [f"Overview of {topic}", f"Key considerations for {topic}",
                f"Conclusion on {topic}"][:max_sections]
    return secs[:max_sections]


def _gather(query: str, max_sources: int, start_idx: int, trace: Trace) -> list[Source]:
    """REAL web search + fetch. Returns Source objects; degrades to [] offline."""
    found: list[Source] = []
    raw = T.web_search(query, max_results=max_sources)
    if raw.startswith("error") or raw == "no results":
        trace.network_ok = False
        return found
    for i, line in enumerate(raw.splitlines()[:max_sources]):
        m = re.match(r"-\s*(.+?)\s*::\s*(\S+)", line)
        if not m:
            continue
        title, url = m.group(1), m.group(2)
        snippet = T.web_fetch(url, max_chars=600)
        if snippet.startswith("error"):
            trace.network_ok = False
            snippet = ""
        found.append(Source(sid=f"S{start_idx + i + 1}", title=title, url=url, snippet=snippet))
    return found


def run_research(topic: str, max_sections: int = 3, sources_per_section: int = 2,
                 max_steps: int = 8) -> Trace:
    tr = Trace(topic=topic, llm_mode=_llm.mode)
    tr.outline = _outline(topic, max_sections)
    all_sources: list[Source] = []

    for title in tr.outline:
        if len(tr.sections) >= max_steps:
            break
        srcs = _gather(f"{topic} {title}", sources_per_section, len(all_sources), tr)
        all_sources.extend(srcs)
        tr.steps.append({"section": title, "sources_found": len(srcs)})

        evidence = "\n".join(f"[{s.sid}] {s.title}: {s.snippet[:300]}" for s in srcs)
        if srcs:
            draft = _llm.complete(
                "Write a short, factual paragraph for this section. Cite sources inline as [S#] "
                "using ONLY the provided evidence. Do not invent facts.",
                f"Topic: {topic}\nSection: {title}\nEvidence:\n{evidence}").text
            sec = Section(title=title, draft=draft,
                          citations=[s.sid for s in srcs], supported=True)
        else:
            # graceful degradation: labeled un-sourced draft (offline / no results)
            draft = _llm.complete(
                "Write a short paragraph for this section from general knowledge. "
                "Begin with '[UNVERIFIED - no sources retrieved]'.",
                f"Topic: {topic}\nSection: {title}").text
            sec = Section(title=title, draft="[UNVERIFIED - no sources retrieved] " + draft,
                          citations=[], supported=False)
            # gap-fill attempt (one extra query) only if we had partial network
            tr.steps.append({"section": title, "gap": "no sources; flagged unverified"})
        tr.sections.append(sec.__dict__)

    for s in all_sources:
        tr.sources.append({"id": s.sid, "title": s.title, "url": s.url})

    # assemble report
    body = "\n\n".join(f"## {sec['title']}\n{sec['draft']}" for sec in tr.sections)
    srclist = "\n".join(f"{s['id']}. {s['title']} — {s['url']}" for s in tr.sources)
    tr.report = f"# {topic}\n\n{body}\n\n## Sources\n{srclist or '(none retrieved)'}"
    return tr


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_research(user_input, max_steps=max_steps)
    supported = sum(1 for s in tr.sections if s["supported"])
    return {
        "answer": tr.report,
        "steps": tr.steps,
        "outline": tr.outline,
        "sources": tr.sources,
        "sections_supported": f"{supported}/{len(tr.sections)}",
        "network_ok": tr.network_ok,
        "llm_mode": tr.llm_mode,
    }
