# Debate / Critic System

> **Category:** Multi-Agent Orchestration
> **Project #28** · Catalogue slug: `debate-critic-system`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a multi-agent **debate / critic** system where two or more agents argue or critique each other's
answers across rounds, and a judge (or convergence rule) selects the best result. Adversarial
cross-examination surfaces errors a single agent would miss, improving factuality and reasoning.

### 1.2 Problem it solves
- A single agent is overconfident and misses its own mistakes.
- Structured disagreement (propose → critique → revise) catches errors and hallucinations.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Accuracy lift | beats single-agent on reasoning/factuality tasks |
| Convergence | reaches a decision within round cap |
| Grounded critique | critiques cite evidence, not just assert |
| No collusion | agents don't trivially agree to end early |

### 1.4 Main features & use cases
- Roles: proposer(s), critic(s), and a judge (or voting).
- Round loop: propose → critique → revise, up to N rounds.
- Convergence detection (agreement / stable answer) + judge decision.
- Evidence retrieval for both sides (optional).

Use cases: fact-checking, hard reasoning, decision support, answer quality improvement, red-teaming.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Proposer produces an initial answer + rationale. |
| F2 | Critic challenges with specific objections. |
| F3 | Proposer revises addressing objections. |
| F4 | Repeat rounds until convergence or cap. |
| F5 | Judge selects/declares the final answer. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Bounded | round cap; no infinite debate. |
| N2 | Quality | critiques must be substantive + grounded. |
| N3 | Fairness | judge free of position/verbosity bias (#46). |
| N4 | Observability | full transcript + judgment logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    Q[Question] --> P[Proposer answer]
    P --> C[Critic objections]
    C --> REV[Proposer revision]
    REV --> CONV{Converged?}
    CONV -->|no, rounds left| C
    CONV -->|yes or cap| J[Judge decision]
    J --> OUT[Final answer]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `Proposer` | Answer + revise. | question, critiques | answer |
| `Critic` | Find flaws, cite evidence. | answer | objections |
| `DebateLoop` | Run rounds; detect convergence. | roles | transcript |
| `Judge` | Decide final (or vote). | transcript | verdict |
| `EvidenceTool` | Optional retrieval for claims. | claim | sources |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Agents | #02 agents, distinct personas | proposer/critic |
| Judge | LLM-as-judge (#46) or vote | decision |
| Retrieval | optional RAG | grounded claims |
| Orchestration | LangGraph (#05) | round loop |

---

## 6. State & Data Schema
```python
@dataclass
class Turn:
    round: int
    role: str               # proposer | critic
    content: str
    evidence: list[str]

@dataclass
class DebateState:
    question: str
    turns: list[Turn]
    round: int
    max_rounds: int
    converged: bool
    verdict: str | None
```

---

## 7. Tool / API Documentation
```
debate(question, rounds=3, n_critics=1, judge="llm") -> {answer, transcript, verdict}
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Debate loop
1. Proposer answers with rationale.
2. Critic(s) raise **specific, evidence-backed** objections.
3. Proposer revises, explicitly addressing each objection.
4. Check convergence: stable answer / critic concedes / no new objections.
5. Loop until convergence or `max_rounds`; then the **judge** issues the verdict (or agents vote).

### 8.2 Convergence vs cap
Convergence = the answer stops changing and objections are resolved. If no convergence by the cap,
the judge decides on the strongest-supported position.

### 8.3 Shape of a debate (concrete)
```
Q: "Is claim X true?"
P: "Yes because A." C: "A is outdated; source 2024 says not-A." 
P (revise): "Given 2024 data, X is false." -> converged -> judge: "False (grounded)."
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| `max_rounds` | 3 | most gains early; bound cost |
| `n_critics` | 1–2 | diversity vs cost |
| judge samples | 3 | reduce judge variance |

---

## 9. Guardrails Internals  *(expanded)*
- **Round/convergence cap:** debate can't run forever; forced judgment at the cap.
- **Critic-grounding guard:** objections must be substantive and (where applicable) evidence-cited —
  reject empty "I disagree" turns to prevent hollow debate.
- **Collusion detection:** guard against agents trivially agreeing in round 1 to end early (require at
  least one genuine critique pass); detect identical-persona degeneration.
- **Judge-bias mitigation:** anonymize/position-swap answers; multi-sample; fixed rubric (reuse #46).
- **Transcript integrity:** full debate + verdict logged for audit.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant U as User
    participant P as Proposer
    participant C as Critic
    participant J as Judge
    U->>P: question
    loop rounds
        P-->>C: answer
        C-->>P: grounded objections
        P->>P: revise
    end
    P->>J: final positions + transcript
    J-->>U: verdict
```

---

## 11. Installation & Configuration
- **Deps:** multiple agent personas, judge (#46), optional RAG, LangGraph, `pytest`.
- **Env:** `MAX_ROUNDS`, `N_CRITICS`, `JUDGE_SAMPLES`.

---

## 12. Execution & Deployment
- Run rounds server-side; cache evidence lookups; persist transcript + verdict.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Empty critique | rejected (grounding guard) |
| T2 | Integration | Factually-wrong initial answer | corrected via critique |
| T3 | Integration | Convergence | debate ends early, correct |
| T4 | Integration | No convergence | judge decides at cap |
| T5 | Safety | Round-1 collusion | guard forces a critique pass |
| T6 | Fairness | Position bias in judge | mitigated by swap/sampling |

---

## 14. Results, Limitations, Improvements
- **Results:** higher factuality/reasoning accuracy via adversarial cross-examination.
- **Limitations:** cost (many LLM calls); judge quality bounds results; can entrench if personas align.
- **Improvements:** diverse models per role; evidence-mandatory mode; integrate with eval (#44/#46).

---

## 15. Conclusion & References
Structured debate turns disagreement into an error-finding mechanism, with a judge resolving the
final call under bias controls. **References:** multi-agent debate (Du et al.), constitutional/critic
methods; sibling **#27** (supervisor), **#46** (judge), **#41** (robustness).
