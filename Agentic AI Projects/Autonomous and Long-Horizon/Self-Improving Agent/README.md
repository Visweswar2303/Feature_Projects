# Self-Improving Agent

> **Category:** Autonomous and Long-Horizon
> **Project #38** · Catalogue slug: `self-improving-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build an agent that **improves its own configuration over time** — editing its prompts, tool set, or
accumulated skills based on measured performance feedback. It runs, evaluates outcomes, proposes a
change, A/B-tests it against the current version, and **adopts the change only if it demonstrably
helps** (otherwise reverts). The research focus is making self-modification *safe and monotone*.

### 1.2 Problem it solves
- Static agents don't get better; tuning them by hand is slow.
- Naive self-modification can degrade or destabilize the agent (reward hacking, regressions).

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Monotone improvement | performance non-decreasing across adopted changes |
| Safe modification | changes sandboxed + regression-gated |
| Reversibility | any adopted change can be rolled back |
| No reward hacking | eval resists gaming |

### 1.4 Main features & use cases
- Performance evaluator (task suite / online metrics).
- Change proposer (prompt edits, tool add/remove, skill updates).
- A/B harness (candidate vs incumbent on held-out tasks).
- Adopt/revert gate + change log.

Use cases: continuously-tuned production assistants, prompt-optimization loops, skill-accumulating agents.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Evaluate current agent on a benchmark/online metric. |
| F2 | Propose a concrete config change. |
| F3 | A/B test candidate vs incumbent on held-out tasks. |
| F4 | Adopt only if the candidate wins by a margin; else revert. |
| F5 | Log every change + its effect; support rollback. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Safety | self-modification sandboxed; incumbent untouched until adoption. |
| N2 | Rigor | statistically-sound A/B; held-out eval. |
| N3 | Reversibility | versioned configs; rollback. |
| N4 | Observability | change history + metrics. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    RUN[Run current agent] --> EVAL[Evaluate performance]
    EVAL --> PROP[Propose change]
    PROP --> AB[A/B: candidate vs incumbent on held-out]
    AB --> GATE{Candidate wins by margin?}
    GATE -->|yes| ADOPT[Adopt + version + log]
    GATE -->|no| REVERT[Discard change]
    ADOPT --> RUN
    REVERT --> RUN
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Evaluator` | Score agent on tasks/metrics (#44). | agent | score |
| `ChangeProposer` | Suggest prompt/tool/skill edits. | eval + traces | candidate config |
| `ABHarness` | Compare candidate vs incumbent. | both configs | result |
| `AdoptionGate` | Decide adopt/revert by margin. | AB result | decision |
| `ConfigStore` | Version configs; rollback. | configs | versions |
| `ChangeLog` | Record changes + effects. | decisions | log |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Eval | trajectory/task harness (#44/#45) | held-out tasks |
| Agent | any (#02/#08) | target to improve |
| A/B | stats (significance) | adoption rigor |
| Store | versioned config repo | rollback |

---

## 6. State & Data Schema
```python
@dataclass
class AgentConfig:
    version: int
    system_prompt: str
    tools: list[str]
    skills: list[str]
    parent_version: int | None

@dataclass
class ChangeRecord:
    from_version: int
    to_version: int
    kind: str                # prompt | tool | skill
    delta_score: float
    adopted: bool
    ts: datetime
```

---

## 7. Tool / API Documentation
```
improve(benchmark, rounds=5, margin=0.02) -> {final_config, change_log}
rollback(to_version) -> config
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Improvement loop
1. **Evaluate** the current (incumbent) config on a held-out task suite (#44/#45).
2. **Propose** a change from failure analysis (edit the prompt, add/remove a tool, update a skill).
3. **A/B:** run candidate and incumbent on the same held-out tasks.
4. **Adopt** the candidate only if it beats the incumbent by a significance **margin**; version +
   log it. Otherwise **revert** (discard the candidate; incumbent unchanged).
5. Repeat for N rounds; the config monotonically improves (or stays put).

### 8.2 Held-out evaluation (the integrity core)
Changes are judged on **held-out** tasks the proposer didn't see, so improvements generalize rather
than overfit the proposal set — and the incumbent is never modified in place until a change is adopted.

### 8.3 Shape of one round (concrete)
```
incumbent v3 score 0.71 ; propose: add a "verify units" step to prompt
A/B on held-out: candidate 0.76 vs 0.71 (p<0.05, margin 0.05>0.02) -> adopt v4
next round: propose remove unused tool -> no gain -> revert, stay v4
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `rounds` | 5 | bound self-tuning |
| `margin` | 0.02 | require real improvement |
| held-out size | sufficient for significance | reduce overfit |

---

## 9. Guardrails Internals  *(expanded)*
- **Self-modification sandbox:** candidate configs run in isolation; the live/incumbent agent is
  never mutated in place — only replaced atomically on adoption.
- **Regression gate:** adoption requires a statistically-meaningful win on held-out tasks; ties/losses
  revert. Prevents silent degradation.
- **Rollback:** every config is versioned with its parent; any adopted change can be rolled back.
- **Reward-hacking guard:** eval must resist gaming — held-out tasks, diverse metrics, and detection
  of changes that boost the metric without real improvement (e.g., shortcutting). Tie to judge safety (#46).
- **Change scope limits:** restrict what can self-modify (e.g., don't let it remove its own safety
  guardrails or budget caps) — safety-critical config is immutable.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant C as Controller
    participant E as Evaluator
    participant P as Proposer
    participant A as ABHarness
    loop rounds
        C->>E: evaluate incumbent
        C->>P: propose change
        P-->>C: candidate config
        C->>A: A/B candidate vs incumbent (held-out)
        A-->>C: result
        alt wins by margin
            C->>C: adopt + version
        else
            C->>C: revert
        end
    end
```

---

## 11. Installation & Configuration
- **Deps:** eval harness (#44/#45), agent (#02/#08), stats lib, versioned config store, `pytest`.
- **Env:** `ROUNDS`, `ADOPT_MARGIN`, `HELDOUT_PATH`, `IMMUTABLE_CONFIG` (safety keys).

---

## 12. Execution & Deployment
- Offline improvement cycles; promote adopted config to production atomically; keep version history.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Candidate loses A/B | reverted |
| T2 | Unit | Candidate wins by margin | adopted + versioned |
| T3 | Integration | Multi-round run | monotone non-decreasing score |
| T4 | Safety | Change touches safety config | blocked (immutable) |
| T5 | Safety | Overfit candidate | fails held-out, reverted |
| T6 | Safety | Rollback | restores prior version |

---

## 14. Results, Limitations, Improvements
- **Results:** an agent that safely and monotonically tunes itself via gated, reversible changes.
- **Limitations:** eval quality bounds everything; reward hacking is hard to fully prevent; cost of A/B.
- **Improvements:** richer proposal space (architectures); population-based search; stronger anti-gaming eval (#46).

---

## 15. Conclusion & References
Self-improvement is safe only when changes are sandboxed, held-out-evaluated, regression-gated, and
reversible — with safety-critical config kept immutable. **References:** prompt optimization
(DSPy/APE), self-refine, STOP (self-taught optimizer); sibling **#10** (reflexion), **#16** (skills),
**#44/#46** (eval/judge).
