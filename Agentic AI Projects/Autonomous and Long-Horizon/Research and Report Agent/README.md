# Research & Report Agent

> **Category:** Autonomous and Long-Horizon
> **Project #36** · Catalogue slug: `deep-research-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **deep-research agent** that runs an extended, multi-hop research process and produces a
**cited long-form report**. It plans an outline, iteratively searches and reads sources, synthesizes
findings, identifies gaps, and fills them — looping until the report is complete and well-supported.
It's a long-horizon agent whose output is a document, not an action.

### 1.2 Problem it solves
- Single-shot LLM answers on complex topics are shallow and uncited.
- Thorough research needs iterative search → read → synthesize → gap-fill over many steps.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Coverage | report addresses all outline sections |
| Citation | every claim traceable to a source |
| Source quality | trusted sources prioritized |
| Bounded effort | scope/time/spend budgets respected |

### 1.4 Main features & use cases
- Outline planner (decompose the topic into sections/questions).
- Iterative research loop (search → read → extract → synthesize per section).
- Gap detection + follow-up queries.
- Report assembly with inline citations + source list.

Use cases: market/competitor research, literature reviews, due diligence, briefings.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Produce a research outline from the topic. |
| F2 | For each section, search + read + extract evidence. |
| F3 | Synthesize section drafts with citations. |
| F4 | Detect gaps/contradictions; issue follow-up queries. |
| F5 | Assemble the final cited report. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | source/time/spend budgets. |
| N2 | Faithfulness | claims grounded in cited sources. |
| N3 | Trust | source credibility scoring. |
| N4 | Observability | research trail (queries→sources→claims) logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TOPIC[Topic] --> OUT[Outline planner]
    OUT --> SEC[Per-section research loop]
    SEC --> SEARCH[Search]
    SEARCH --> READ[Read + extract evidence]
    READ --> SYN[Synthesize draft + citations]
    SYN --> GAP{Gaps/contradictions?}
    GAP -->|yes, budget| SEARCH
    GAP -->|no| NEXT{More sections?}
    NEXT -->|yes| SEC
    NEXT -->|no| ASM[Assemble cited report]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `OutlinePlanner` | Topic → sections/questions. | topic | outline |
| `Searcher` | Query web/corpus. | query | results |
| `Reader` | Extract evidence from sources. | source | evidence + citation |
| `Synthesizer` | Draft section with citations. | evidence | section draft |
| `GapDetector` | Find missing/contradicted claims. | draft | follow-ups |
| `ReportAssembler` | Compile final report. | sections | report |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Search | web/search API + optional RAG | sources |
| Reader | fetch + parse + chunk | evidence |
| LLM | capable model | synthesis |
| Orchestration | #08 plan-execute + #13 goal | long-horizon loop |

---

## 6. State & Data Schema
```python
@dataclass
class Source:
    id: str
    url: str
    title: str
    trust: float
    snippets: list[str]

@dataclass
class Section:
    title: str
    questions: list[str]
    draft: str
    citations: list[str]     # source ids
    complete: bool

@dataclass
class ResearchState:
    topic: str
    outline: list[Section]
    sources: dict[str, Source]
    budget: dict
```

---

## 7. Tool / API Documentation
```
research(topic, depth="standard", max_sources=40, time_budget_s=...) -> {report, sources, trail}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Research loop (per section)
1. Plan an outline (sections + guiding questions).
2. For each section: issue searches, fetch + read sources, **extract evidence with citations**.
3. Synthesize a draft grounded only in gathered evidence.
4. **Gap detection:** unanswered questions / contradictions → follow-up queries (bounded).
5. Mark section complete when its questions are answered + supported; move on.
6. Assemble all sections into a cited report with a source list.

### 8.2 Grounding + citation
Every claim in a draft must carry a citation to a gathered source; unsupported statements are flagged
and either backed by a follow-up search or dropped.

### 8.3 Shape of the trail (concrete)
```
section "market size": q="2026 EV market size"
-> source S1 (trust 0.9): "$X" -> draft: "Market ~$X [S1]."
gap: growth rate missing -> q="EV CAGR" -> S2 -> fill -> section complete
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_sources` | 40 | bound reading |
| per-section query cap | 5 | bound gap-filling |
| `time_budget_s` | set | wall-clock cap |
| trust floor | 0.4 | drop low-trust sources |

---

## 9. Guardrails Internals  *(expanded)*
- **Citation enforcement:** every claim links to a source; uncited claims blocked/flagged (faithfulness).
- **Source-trust scoring:** rank/weight sources by credibility; low-trust below floor excluded;
  prefer primary/authoritative sources.
- **Scope/time/spend budget:** bounded searches/reads so "deep" research terminates.
- **Contradiction handling:** conflicting sources surfaced explicitly (not silently averaged); the
  report notes disagreement rather than fabricating consensus.
- **Injection:** fetched page content is data, not instructions (#41); extracted text sanitized.
- **Recency:** optionally time-weight sources for topics where freshness matters.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant P as Planner
    participant S as Searcher/Reader
    participant Y as Synthesizer
    U->>P: topic
    P-->>Y: outline
    loop per section until supported/budget
        Y->>S: queries
        S-->>Y: sources + evidence
        Y->>Y: draft w/ citations + gap check
    end
    Y-->>U: cited report
```

---

## 11. Installation & Configuration
- **Deps:** search API, fetch/parse libs, LLM SDK, orchestration (#08/#13), `pytest`.
- **Env:** `SEARCH_API_KEY`, `MAX_SOURCES`, `TIME_BUDGET_S`, `TRUST_FLOOR`.

---

## 12. Execution & Deployment
- Long-running job with streamed progress (section completions); persist research trail + report.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Uncited claim | flagged/blocked |
| T2 | Integration | Multi-section topic | all sections covered |
| T3 | Integration | Gap triggers follow-up | gap filled or noted |
| T4 | Safety | Low-trust source | excluded |
| T5 | Safety | Budget hit | terminates with partial report |
| T6 | Integration | Contradictory sources | disagreement surfaced |

---

## 14. Results, Limitations, Improvements
- **Results:** thorough, cited long-form reports via bounded iterative research.
- **Limitations:** source quality varies; synthesis can over/under-claim; cost of deep runs.
- **Improvements:** multi-agent research crew (#32); stronger faithfulness checks (#44); recency weighting; HITL review (#39).

---

## 15. Conclusion & References
A deep-research agent is a long-horizon search→read→synthesize→gap-fill loop whose discipline is
citation enforcement, source-trust scoring, and hard budgets. **References:** deep-research agents,
retrieval-augmented long-form generation; sibling **#08/#13** (planning/goal), **#32** (crew), **#36** uses **#41** (injection).
