# Memory-Consolidation Agent

> **Category:** Memory and State
> **Project #18** · Catalogue slug: `memory-consolidation`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a background **"sleep" process** that periodically **consolidates** an agent's memory:
merging duplicate episodes, distilling episodes into semantic facts, summarizing clusters, decaying
stale items, and pruning low-value content. Inspired by how biological memory consolidates during
sleep. It keeps the memory stores small, consistent, and high-signal over long lifetimes.

### 1.2 Problem it solves
- Raw memory (episodic #14, semantic #15) grows unbounded and noisy over time.
- Duplicates, contradictions, and stale items degrade recall quality and inflate cost.
- Consolidation transfers short-term episodes into durable, compact knowledge.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Store compaction | significant size reduction without recall loss |
| No data loss (load-bearing) | important memories preserved/merged, not dropped |
| Recall quality | recall precision stable or improved post-consolidation |
| Bounded cost | consolidation runs within a budget |

### 1.4 Main features & use cases
- Clustering of related episodes.
- Episode → semantic fact distillation (short-term → long-term transfer).
- Deduplication + conflict resolution.
- Decay + pruning by salience/recency; forgetting curve.

Use cases: long-lived assistants/companions, agents accumulating months of memory.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Cluster related episodes. |
| F2 | Summarize clusters into compact summaries. |
| F3 | Distill recurring episodes into semantic facts (#15). |
| F4 | Deduplicate + resolve conflicts. |
| F5 | Decay salience; prune below a floor. |
| F6 | Run on schedule / idle trigger without blocking live agent. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | no loss of load-bearing memory; reversible where possible. |
| N2 | Isolation | runs offline; doesn't disrupt live recall. |
| N3 | Bounded | consolidation compute/token budget. |
| N4 | Observability | before/after metrics + change log. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    TRIG[Schedule / idle trigger] --> SNAP[Snapshot stores]
    SNAP --> CLUS[Cluster related episodes]
    CLUS --> SUM[Summarize clusters]
    SUM --> DIST[Distill -> semantic facts]
    DIST --> DEDUP[Dedup + resolve conflicts]
    DEDUP --> DECAY[Decay salience + prune]
    DECAY --> WRITE[Write back + change log]
    WRITE --> VERIFY[Verify recall quality]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Trigger` | Schedule / idle detection. | clock/signals | run event |
| `Clusterer` | Group related episodes. | episodes | clusters |
| `Summarizer` | Compress clusters. | cluster | summary |
| `Distiller` | Episodes → facts. | episodes | semantic facts |
| `Deduper` | Merge dups, resolve conflicts. | items | clean set |
| `Decayer` | Salience decay + prune. | items | pruned set |
| `Verifier` | Recall-quality check post-run. | before/after | metrics |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Stores | episodic (#14) + semantic (#15) | inputs/outputs |
| Clustering | embedding k-means / HDBSCAN | group episodes |
| LLM | capable model | summarize + distill |
| Scheduler | cron/worker/idle hook | background run |

---

## 6. State & Data Schema
```python
@dataclass
class ConsolidationRun:
    id: str
    started: datetime
    episodes_in: int
    facts_out: int
    pruned: int
    merged: int
    recall_before: float
    recall_after: float
```
Change log row per mutation (merge/distill/prune) for auditability + rollback.

---

## 7. Tool / API Documentation
```
consolidate(budget_tokens=..., dry_run=False) -> ConsolidationRun
rollback(run_id) -> ok
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Consolidation cycle (offline)
1. Snapshot episodic + semantic stores (for rollback).
2. Cluster related episodes by embedding similarity.
3. Summarize each cluster into a compact representation.
4. Distill recurring/stable patterns into **semantic facts** (short→long-term transfer).
5. Deduplicate + resolve conflicts (defer to #15's conflict policy).
6. Apply **decay** (salience × time) and **prune** below the floor.
7. Write back; log every change; verify recall quality didn't regress.

### 8.2 Forgetting curve
Salience decays over time unless reinforced by recall; low-salience, old, low-utility items are
pruned — bounded forgetting, not random loss.

### 8.3 Shape of one run (concrete)
```
in: 1200 episodes (many "asked weather" dups)
-> cluster -> summarize -> distill fact (user checks weather daily, metric)
-> prune 400 stale low-salience -> out: 180 episodes + 40 facts; recall +2%
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `budget_tokens` | per run | bound LLM cost |
| `salience_floor` | 0.1 | prune threshold |
| `half_life` | 30d | decay rate |
| schedule | nightly/idle | offline window |

---

## 9. Guardrails Internals  *(expanded)*
- **Data-loss guard:** snapshot + change log + `rollback`; load-bearing/pinned memories exempt from pruning.
- **Merge-conflict handling:** conflicting facts resolved via #15 policy, never silently dropped.
- **Dry-run mode:** preview changes + projected recall impact before committing.
- **Recall-regression gate:** if post-run recall quality drops beyond a threshold, auto-rollback.
- **Isolation:** runs on a snapshot so live recall is never disrupted mid-consolidation.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant T as Trigger
    participant C as Consolidator
    participant S as Stores
    participant V as Verifier
    T->>C: run (scheduled/idle)
    C->>S: snapshot
    C->>C: cluster + summarize + distill + dedup + decay
    C->>S: write back + change log
    C->>V: recall-quality check
    alt regression
        V-->>C: rollback
    end
```

---

## 11. Installation & Configuration
- **Deps:** memory stores (#14/#15), clustering lib, LLM SDK, scheduler, `pytest`.
- **Env:** `CONSOLIDATION_BUDGET`, `SALIENCE_FLOOR`, `HALF_LIFE_DAYS`, `SCHEDULE`.

---

## 12. Execution & Deployment
- Background worker on a schedule or idle hook; per-user scoping; snapshots retained for rollback window.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Cluster dup episodes | grouped |
| T2 | Unit | Distill recurring pattern → fact | fact created |
| T3 | Integration | Full run compacts store | smaller, recall ≥ before |
| T4 | Safety | Pinned memory | never pruned |
| T5 | Safety | Dry-run | previews, no mutation |
| T6 | Safety | Recall regression | auto-rollback |

---

## 14. Results, Limitations, Improvements
- **Results:** compact, consistent, high-signal memory over long lifetimes; short→long-term transfer.
- **Limitations:** summarization loss; clustering errors; scheduling overhead.
- **Improvements:** importance-aware distillation; link to procedural-skill extraction (#16); online incremental consolidation.

---

## 15. Conclusion & References
Consolidation is the agent's "sleep": it merges, distills, decays, and prunes memory so stores stay
small and sharp without losing what matters. **References:** generative-agents reflection, MemGPT,
memory-decay models; sibling **#14** (episodic), **#15** (semantic), **#16** (procedural).
