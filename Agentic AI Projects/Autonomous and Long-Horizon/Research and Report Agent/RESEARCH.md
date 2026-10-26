# Research & Report Agent — Research Notes

> Project #36 · Category: Autonomous & Long-Horizon
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Produce a **thorough, cited** long-form answer to an open research topic — the kind of task where a
single LLM completion is shallow and unsourced. This requires an iterative, outline-driven loop over
a real information environment, with **citation discipline** (every claim traceable to a retrieved
source) and **bounded effort**.

## 2. Method — outline-driven iterative research
1. **Plan**: an LLM produces a section outline (titles + implicit guiding questions) for the topic.
2. **Gather** (per section): issue a **real** `web_search` query, `web_fetch` the top sources,
   extract short evidence snippets; assign each a citation id `S#`.
3. **Synthesize** (per section): the LLM writes a paragraph grounded **only** in the gathered
   evidence, citing inline as `[S#]`.
4. **Gap check**: a section with no retrieved sources is **flagged `[UNVERIFIED]`** rather than
   silently presented as fact.
5. **Assemble**: concatenate sections + a numbered source list.

This mirrors retrieval-augmented long-form generation / "deep research" agents: the loop is
search→read→synthesize→gap-fill, and the research discipline is in the citation/faithfulness
constraints, not the generation.

## 3. Implementation
`app/agent.py`: `run_research(topic, max_sections, sources_per_section, max_steps) -> Trace`.
`_gather` performs **real HTTP** via `web_search`/`web_fetch` and detects network failure, setting
`network_ok=False`. **Graceful degradation**: with no network/sources, the agent still outputs an
outline and drafts, but every unsupported section is explicitly prefixed `[UNVERIFIED - no sources
retrieved]` — so the citation-integrity invariant (no silently-unsourced claim) holds even offline.

## 4. Evaluation
`app/eval.py` reports:

| Metric | offline (no network) |
|---|---|
| coverage (all outline sections drafted) | 1.0 |
| citation_integrity (cited OR flagged) | 1.0 |
| avg_sources | 0.0 (network blocked here) |
| report_assembled | 1.0 |

**Caveat**: the web tools are real; this sandbox has no outbound network, so sources=0 and sections
are flagged `[UNVERIFIED]`. The point the eval proves offline is the **integrity invariant** and the
loop mechanics. With `OPENAI_API_KEY` + network, `avg_sources` rises and sections carry real `[S#]`
citations to fetched URLs — rerun `python -m app.eval` to measure.

## 5. Limitations
- Source-trust scoring is minimal (take top-k results); production needs credibility ranking + dedup
  + recency weighting.
- Single search engine (DuckDuckGo HTML); brittle to markup changes.
- Synthesis faithfulness relies on the prompt constraint; a separate grounding/faithfulness checker
  (project #44) would verify claims against snippets.

## 6. References
- Retrieval-augmented generation (Lewis et al., 2020) and "deep research" agent patterns.
- Self-RAG / CRAG (grounding + gap-filling) — projects #29/#30 in the Gen AI catalogue.
- Related: **#44** trajectory/faithfulness eval, **#32** Role-Playing Crew (researcher→writer→reviewer),
  **#20** Web-Browsing Agent (the retrieval substrate).
