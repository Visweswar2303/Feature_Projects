# Agent-as-Judge Framework

> **Category:** Agent Evaluation
> **Project #46** · Catalogue slug: `agent-as-judge`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a framework where **an agent evaluates another agent** — judging its reasoning, actions, and
output against a rubric. It extends "LLM-as-judge" to the agentic setting: the judge can *inspect the
trajectory*, *re-run checks*, and *use tools* to verify claims, giving a richer, more grounded
verdict than a text-only judge — while controlling for the well-known judge biases.

### 1.2 Problem it solves
- Human evaluation doesn't scale; simple metrics miss nuance.
- A text-only LLM judge can't verify tool results or inspect the path; an *agentic* judge can.
- Judges have biases (position, verbosity, self-preference) that must be mitigated.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Agreement with humans | high correlation with human ratings |
| Grounded verdicts | judge verifies claims, not just opines |
| Bias control | position/verbosity/self-preference mitigated |
| Calibration | scores calibrated + consistent |

### 1.4 Main features & use cases
- Rubric-driven evaluation (pointwise + pairwise).
- Agentic judge: inspects trajectory, uses verification tools, re-checks facts.
- Bias mitigation (position-swap, anonymization, multi-sample, length-control).
- Calibration against a labeled set.

Use cases: scoring agent outputs, pairwise model comparison, reward signal for #38, quality gates.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Load a rubric (criteria + scales). |
| F2 | Pointwise scoring of a single agent run. |
| F3 | Pairwise comparison of two runs. |
| F4 | Verify claims using tools (agentic judging). |
| F5 | Apply bias-mitigation (swap/anon/sampling). |
| F6 | Calibrate against labeled examples. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Reliability | consistent, calibrated scores. |
| N2 | Fairness | bias-controlled. |
| N3 | Groundedness | verify, don't just assert. |
| N4 | Observability | judge rationale logged. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    SUBJ[Subject run: output + trajectory] --> RUBRIC[Load rubric]
    RUBRIC --> JUDGE[Agentic judge]
    JUDGE --> VERIFY[Verify claims via tools]
    VERIFY --> SCORE[Pointwise / pairwise score]
    SCORE --> BIAS[Bias mitigation: swap/anon/sample]
    BIAS --> CAL[Calibration]
    CAL --> VERDICT[Verdict + rationale]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `RubricStore` | Criteria + scales. | rubric | rubric |
| `JudgeAgent` | Evaluate (with tools). | subject, rubric | raw score + rationale |
| `Verifier` | Tool-check factual claims. | claims | verification |
| `BiasMitigator` | Swap/anon/sample. | comparisons | debiased score |
| `Calibrator` | Align to labeled set. | scores | calibrated score |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Judge | capable LLM + tools | agentic judging |
| Verification | search/code/DB tools | claim checks |
| Calibration | labeled dev set | alignment |
| Stats | agreement metrics | human correlation |

---

## 6. State & Data Schema
```python
@dataclass
class Rubric:
    criteria: list[dict]     # {name, scale, guidance}

@dataclass
class Verdict:
    mode: str                # pointwise | pairwise
    scores: dict[str, float]
    winner: str | None       # pairwise
    rationale: str
    verifications: list[dict]
    confidence: float
```

---

## 7. Tool / API Documentation
```
judge(subject_run, rubric) -> Verdict
compare(run_a, run_b, rubric) -> Verdict   # pairwise, position-swapped
calibrate(labeled_set) -> calibration params
```

---

## 8. Agent-Loop Internals  *(expanded)*  — *judging mechanics in place of a reasoning loop*

### 8.1 Agentic judging loop
1. Load the rubric; read the subject's output **and** trajectory.
2. For factual/verifiable claims, the judge **uses tools** to check them (search, run the code, query
   the DB) rather than trusting the subject's assertions.
3. Score each rubric criterion (pointwise) or compare two runs (pairwise).
4. Apply bias mitigation; calibrate; emit verdict + rationale + verifications.

### 8.2 Why agentic beats text-only
A text judge takes "the answer is 42" at face value; an agentic judge can *recompute* and catch that
it's wrong — grounding the verdict in verification, not vibes.

### 8.3 Shape of a judgment (concrete)
```
subject claims "revenue grew 20%" -> judge runs the numbers tool -> actual 12%
criterion "factual accuracy": 2/5 (unverified claim wrong)
rationale cites the verification
```

### 8.4 Tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| samples | 3 | reduce variance |
| position swap | on (pairwise) | anti position-bias |
| length control | on | anti verbosity-bias |

---

## 9. Guardrails Internals  *(expanded)*
- **Position-bias guard:** in pairwise mode, evaluate both orders (A,B) and (B,A); inconsistent →
  down-weight or tie.
- **Verbosity-bias guard:** control for length so longer ≠ better; penalize padding.
- **Self-preference guard:** anonymize which model/agent produced each output; a judge shouldn't favor
  its own family. Prefer a judge from a different model where possible.
- **Groundedness:** verifiable claims must be tool-checked; unverifiable confident claims penalized.
- **Calibration:** align scores to a human-labeled dev set; report agreement.
- **Rationale logging:** verdicts carry reasons + verifications (auditable, anti-arbitrary).

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant S as Subject run
    participant J as Judge agent
    participant V as Verification tools
    S-->>J: output + trajectory
    J->>V: verify claims
    V-->>J: checks
    J->>J: score (bias-mitigated) + calibrate
    J-->>S: verdict + rationale
```

---

## 11. Installation & Configuration
- **Deps:** judge LLM + tools, calibration set, stats, `pytest`.
- **Env:** `JUDGE_MODEL`, `JUDGE_SAMPLES`, `POSITION_SWAP=true`, `CALIBRATION_SET`.

---

## 12. Execution & Deployment
- Use as the scoring backend for #44/#45 and the reward signal for #38; log verdicts + rationales.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Pairwise position swap | consistent winner or tie |
| T2 | Unit | Verbose-but-wrong vs concise-right | concise-right wins |
| T3 | Integration | Wrong numeric claim | caught via verification |
| T4 | Fairness | Self-authored output | no self-preference (anon) |
| T5 | Rigor | Calibration | scores align to human labels |

---

## 14. Results, Limitations, Improvements
- **Results:** scalable, grounded, bias-controlled evaluation that correlates with human judgment.
- **Limitations:** judge is still an LLM (imperfect); verification tools have limits; cost.
- **Improvements:** ensemble/jury of judges; stronger verification; continuous calibration; feed #38.

---

## 15. Conclusion & References
An agent-as-judge grounds evaluation in verification and controls for known judge biases — a scalable
stand-in for human rating when built carefully. **References:** LLM-as-judge (MT-Bench), judge-bias
studies, agent-as-a-judge; sibling **#44** (trajectory), **#45** (benchmark), **#28** (debate), **#38** (reward).
