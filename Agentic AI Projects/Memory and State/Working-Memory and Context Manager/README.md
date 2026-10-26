# Working-Memory & Context Manager

> **Category:** Memory and State
> **Project #17** · Catalogue slug: `working-memory-manager`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build the agent's **working memory**: the subsystem that decides **what goes in the limited context
window right now**. It assembles the active context from system prompt, recent turns, recalled
long-term memory, scratchpad, and tool results — and when space runs low, it **summarizes, compresses,
evicts, or pages** content in and out. This is the "RAM manager" of the agent.

### 1.2 Problem it solves
- The context window is finite; naive agents overflow it or waste it on low-value content.
- Load-bearing facts get evicted by careless truncation, corrupting the agent.
- Good context assembly is often the biggest lever on agent quality.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Never overflow | 100% of calls fit the window |
| Preserve load-bearing content | pinned items never evicted |
| Quality under pressure | task success stable as context fills |
| Efficient packing | high useful-token ratio |

### 1.4 Main features & use cases
- Context budget accounting (token estimate per segment).
- Priority-based assembly (system > pinned > recent > recalled > scratchpad).
- Compression (summarize), eviction (drop), paging (store + recall on demand).
- Pinning of load-bearing items (goal, key facts, active plan).

Use cases: every long-running agent; pairs with conversational (#04) and all memory projects (#14–#19).

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Estimate tokens per context segment. |
| F2 | Assemble context by priority within the budget. |
| F3 | Compress (summarize) low-priority segments when needed. |
| F4 | Evict / page out content that doesn't fit. |
| F5 | Pin load-bearing items (never evicted). |
| F6 | Page in previously evicted content on demand. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | pinned content invariant across compaction. |
| N2 | Performance | assembly fast; summarization cached. |
| N3 | Observability | what was kept/compressed/evicted logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    SEG[Segments: system, pinned, recent, recalled, scratchpad, tools] --> EST[Token estimate]
    EST --> FIT{Fits budget?}
    FIT -->|yes| ASM[Assemble context]
    FIT -->|no| PRIO[Order by priority]
    PRIO --> COMP[Compress low-priority]
    COMP --> EVICT[Evict/page out overflow]
    EVICT --> ASM
    ASM --> MODEL[Model call]
    PAGE[(Paged-out store)] <-. page in/out .-> EVICT
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `TokenEstimator` | Estimate segment sizes. | segments | token counts |
| `PriorityPolicy` | Rank segments; mark pinned. | segments | ordered list |
| `Compressor` | Summarize low-priority content. | segment | summary |
| `Evictor` | Drop/page out overflow. | ordered list | fitted context |
| `PageStore` | Hold evicted content for recall. | segments | paged items |
| `Assembler` | Build final prompt. | fitted segments | prompt |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Tokenizer | model tokenizer | accurate estimates |
| Summarizer | same/smaller LLM | compression |
| Page store | KV / vector store | page-in on demand |

---

## 6. State & Data Schema
```python
@dataclass
class Segment:
    kind: str            # system|pinned|recent|recalled|scratchpad|tool
    content: str
    priority: int
    pinned: bool
    tokens: int
    summary: str | None

@dataclass
class WorkingMemory:
    segments: list[Segment]
    budget: int
    paged_out: list[Segment]
```

---

## 7. Tool / API Documentation
```
assemble(segments, budget) -> prompt
page_in(query) -> list[Segment]
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Assembly policy
1. Estimate tokens for all candidate segments.
2. If total ≤ budget → assemble as-is.
3. Else order by priority: **system → pinned → active goal/plan → recent turns → recalled memory →
   scratchpad → raw tool results**.
4. **Compress** the lowest-priority segments (summarize) first.
5. If still over → **evict / page out** lowest-priority content to the page store.
6. Assemble within budget; log the decisions.

### 8.2 Pinning (the safety rule)
The goal, success criteria, active plan, and explicitly-pinned facts are **never compressed away or
evicted**. This prevents the classic failure where truncation silently drops the thing the agent
needs most.

### 8.3 Paging
Evicted content isn't lost — it's stored and can be **paged back in** when a later turn references it
(MemGPT-style virtual context).

### 8.4 Shape under pressure (concrete)
```
budget 8k; segments total 12k
-> compress oldest 6 turns (3k -> 0.6k)
-> page out raw tool dump (2.5k -> recall on demand)
-> pinned goal+plan untouched -> fits 7.8k
```

### 8.5 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `budget` | ~70% window | headroom for output |
| compress order | low-priority first | protect important content |
| `summary_ratio` | ~5:1 | compression target |

---

## 9. Guardrails Internals  *(expanded)*
- **Pinned-invariant guard:** compaction must preserve every pinned segment (verified post-assembly).
- **Over-summarization guard:** don't compress below a floor that loses load-bearing detail; keep
  originals paged for recall.
- **Budget hard-cap:** assembled prompt never exceeds the window (prevents API errors / truncation).
- **Eviction audit:** log every compression/eviction so silent context loss is detectable.
- **Injection containment:** tool-result segments stay labeled as data, not instructions (#41).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant W as WorkingMemory
    participant C as Compressor
    participant P as PageStore
    A->>W: candidate segments + budget
    W->>W: estimate + order by priority
    alt over budget
        W->>C: compress low-priority
        W->>P: page out overflow
    end
    W-->>A: fitted prompt (pinned intact)
```

---

## 11. Installation & Configuration
- **Deps:** tokenizer, summarizer LLM, page store, `pytest`.
- **Env:** `CONTEXT_BUDGET`, `SUMMARY_RATIO`, `PAGE_STORE_URL`.

---

## 12. Execution & Deployment
- Invoked before every model call; cache summaries keyed by content hash.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Under budget | no compression |
| T2 | Unit | Pinned preserved under pressure | pinned present |
| T3 | Integration | Overflow | compresses + pages, fits budget |
| T4 | Integration | Reference paged content | page-in succeeds |
| T5 | Safety | Summary floor | load-bearing detail retained |
| T6 | Safety | Assembled never exceeds window | hard cap holds |

---

## 14. Results, Limitations, Improvements
- **Results:** stable, overflow-free context with protected load-bearing content.
- **Limitations:** summarization loss; priority policy is heuristic.
- **Improvements:** learned relevance scoring; tighter integration with memory recall (#14/#15) + consolidation (#18).

---

## 15. Conclusion & References
Working memory is the agent's context manager: priority assembly + compression + paging under a hard
budget, with pinning to protect what matters. **References:** MemGPT virtual context, context
engineering; sibling **#04** (conversation), **#14/#15/#18** (memory).
