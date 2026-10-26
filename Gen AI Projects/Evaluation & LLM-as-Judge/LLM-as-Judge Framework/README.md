# LLM-as-Judge Framework

> **Category:** Evaluation & LLM-as-Judge · **Project #40** · slug `eval-llm-judge`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A framework to **grade LLM outputs with an LLM judge** — pointwise scoring and pairwise comparison — with explicit mitigation of known judge biases (position, verbosity, self-preference) and calibration against humans (MT-Bench/Chatbot Arena; Zheng et al., 2023).
**Problem:** human eval doesn't scale; naive LLM judges are biased. **Objectives:** reliable, calibrated, bias-controlled automated grading.
**Use cases:** evaluate any generation task; DPO win-rate (#22); RAG answers (#39); regression (#42).

## 2. Requirements
**Functional:** pointwise (rubric score) + pairwise (A vs B) grading; bias mitigation; calibration vs human labels; aggregate. **Non-functional:** reproducibility, documented bias controls.

## 3. Architecture
```mermaid
flowchart LR
    OUT[Candidate outputs] --> MODE{Pointwise / Pairwise}
    MODE --> PW[Pairwise judge]
    MODE --> PT[Pointwise judge]
    PW --> BIAS[Bias controls]
    PT --> BIAS
    BIAS --> CAL[Calibrate vs human subset]
    CAL --> AGG[Aggregate scores]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Rubric manager | scoring criteria |
| Pointwise judge | score one output on a rubric |
| Pairwise judge | pick better of two |
| Bias controller | position swap, verbosity control, self-pref guard |
| Calibrator | compare judge vs human labels |
| Aggregator | win-rates / mean scores + CIs |

## 5. Tech Stack
Judge LLM · rubric prompts · human-labeled calibration set · MT-Bench-style methodology (Zheng et al., 2023).

## 6. Data & Schema
```mermaid
erDiagram
    JUDGMENT { uuid id PK; string mode; uuid item_id; string a; string b; string verdict; float score; bool swapped }
    HUMAN_LABEL { uuid id PK; uuid item_id; string verdict }
```

## 7. API
`POST /judge/pointwise {output, rubric}` → `{score, rationale}` · `POST /judge/pairwise {a, b}` → `{winner, confidence}` · `POST /calibrate` → agreement with humans.

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval provides **reference material/rubrics** to ground judgments — retrieve the gold answer or scoring guideline so the judge grades against evidence, not vibes.
| Technique | Role |
|-----------|------|
| Reference retrieval | fetch gold answer/rubric for grounded grading |
| Few-shot rubric exemplars | retrieve calibrated examples |
### 8.2 Shape
```jsonc
{ "mode":"pairwise","a":"...","b":"...","reference":"gold answer...","winner":"a","swapped_check":"consistent" }
```
### 8.3 Ablation
reference-grounded vs reference-free judging; pointwise vs pairwise reliability.

## 9. Guardrails Internals  ⭐ (judge-bias mitigation is the point)
```mermaid
flowchart LR
    J[Judgment] --> G1[Position-bias control - swap A/B, require consistency]
    G1 --> G2[Verbosity-bias control - normalize length influence]
    G2 --> G3[Self-preference guard - judge != generator or disclose]
    G3 --> G4[Calibration vs human labels]
    G4 --> G5[Confidence/abstain on disagreement]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Position bias | evaluate both orders; only count consistent verdicts |
| Verbosity bias | control for length; penalize padding |
| Self-preference | avoid judging own family's outputs, or disclose |
| Human calibration | track judge–human agreement; recalibrate if low |
| Abstention | low-confidence/inconsistent → abstain, don't guess |

**Failure handling:** order-inconsistent verdict → tie/abstain; low human agreement → revise rubric/judge.

## 10. Workflow
```mermaid
sequenceDiagram
    participant F as Framework
    participant J as Judge
    F->>J: pairwise(a,b)
    F->>J: pairwise(b,a)  %% swap
    J-->>F: verdicts
    F->>F: keep only consistent
    F->>F: calibrate vs human subset
    F-->>F: aggregate win-rates + CI
```

## 10b. Backend Design
Judge service with pointwise/pairwise modes; bias-control middleware (order swap, length normalization); calibration store; aggregate with confidence intervals.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Grading view | rubric scores / pairwise verdicts + rationales |
| Bias dashboard | position/verbosity effects, consistency rate |
| Calibration report | judge vs human agreement |
| Leaderboard | aggregated win-rates |

State: Idle→Judging→Calibrated→Report.

## 11–12. Install/Deploy
Env: `JUDGE_MODEL`, `CALIBRATION_SET`, `SWAP_CHECK=on`. Reproducible prompts.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | clearly better output | judge prefers it, order-consistent |
| T2 | A/B order swapped | verdict stable |
| T3 | verbose-but-worse output | not preferred (verbosity control) |
| T4 | judge's own family output | self-pref guard applies |
| T5 | human-labeled subset | agreement within threshold |
| T6 | ambiguous pair | abstains/ties |

## 14. Results, Limitations, Improvements
**Results:** calibrated, bias-controlled LLM judging approximates human preference at scale. **Limitations:** residual bias; domain-dependent reliability; cost. **Improvements:** ensemble judges, learned calibration, uncertainty estimates.

## 15. Conclusion & References
An LLM-as-judge framework whose core contribution is systematic bias mitigation + human calibration. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: used by #22, #39, #42, #36.
