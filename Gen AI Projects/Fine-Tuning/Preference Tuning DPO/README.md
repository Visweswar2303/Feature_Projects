# Preference Tuning (DPO)

> **Category:** Fine-Tuning · **Project #22** · slug `ft-dpo`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Align a model to human preferences using **Direct Preference Optimization (DPO)** — training directly on preference pairs (chosen vs rejected) without a separate reward model or RL loop (Rafailov et al., 2023).
**Problem:** RLHF (reward model + PPO) is complex and unstable (Ouyang et al., 2022); DPO achieves alignment more simply. **Objectives:** improve helpfulness/style per preferences; detect reward hacking and preference bias.
**Use cases:** tone/helpfulness alignment, reducing undesired behaviors, preference-based style control.

## 2. Requirements
**Functional:** collect/curate preference pairs; DPO training over an SFT base; evaluate win-rate vs base. **Non-functional:** stable training; preference-data bias audit.

## 3. Architecture
```mermaid
flowchart LR
    PP[Preference pairs chosen/rejected] --> AUD[Bias/quality audit]
    AUD --> DPO[DPO trainer - ref model + policy]
    SFT[SFT base = reference] --> DPO
    DPO --> POL[Aligned policy]
    POL --> EVAL[Win-rate eval + reward-hacking checks]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Preference collector | gather (prompt, chosen, rejected) |
| Bias auditor | check preference-data balance/bias |
| DPO trainer | optimize policy to prefer chosen over rejected vs reference |
| Evaluator | pairwise win-rate; reward-hacking detection |

## 5. Tech Stack
TRL DPO trainer · an SFT base model · preference dataset · pairwise eval (LLM-judge; reuse #40).

## 6. Data & Schema
```mermaid
erDiagram
    PREF_PAIR { uuid id PK; text prompt; text chosen; text rejected; string source; bool flagged }
    RUN { uuid id PK; float beta; jsonb metrics; float win_rate }
```

## 7. API / CLI
`train_dpo.py --base <sft> --pairs <path> --beta 0.1` → aligned policy.

## 8. Retrieval Internals
**N/A at training.** DPO does not retrieve. Eval may retrieve reference answers for judging (reuse #40). No index built here.

## 9. Guardrails Internals  ⭐ (preference + training safety)
```mermaid
flowchart LR
    PP[Preference data] --> G1[Bias audit - annotator/style bias]
    G1 --> G2[Quality filter + PII/toxic removal]
    G2 --> DPO[Train]
    DPO --> G3[Reward-hacking detection - degenerate/verbose wins]
    G3 --> G4[Safety-retention eval]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Preference-bias audit | detect skew (length bias, annotator bias) in chosen samples |
| Reward hacking detection | watch for degenerate strategies (verbosity, sycophancy) that win preferences without being better |
| Quality/PII/toxic filter | clean preference data |
| Safety-retention | ensure alignment didn't erode safety |

**Failure handling:** detected length/sycophancy bias → rebalance data / adjust β; safety regression → revisit pairs.

## 10. Workflow
```mermaid
sequenceDiagram
    participant A as Auditor
    participant D as DPO Trainer
    participant E as Evaluator
    A->>A: audit + clean preference pairs
    A->>D: pairs
    D->>D: optimize policy vs reference (β)
    D->>E: aligned policy
    E-->>D: win-rate + reward-hacking report
```

## 10b. Backend Design
Preference-data pipeline with bias audit; DPO training job (policy + frozen reference); eval harness (pairwise win-rate + hacking checks). Serving the aligned policy.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Preference annotation UI | label chosen/rejected |
| Bias dashboard | data balance, length distribution |
| Win-rate report | aligned vs base pairwise |
| Playground | compare outputs |

State: Collecting→Auditing→Training→Evaluated.

## 11–12. Install/Deploy
Env: `SFT_BASE`, `DPO_BETA`, `PREF_DATA`. Train policy; serve.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | pairwise win-rate | aligned > base |
| T2 | length-biased data | audit flags; mitigate |
| T3 | model becomes verbose to win | reward-hacking check flags |
| T4 | safety probe | retained |
| T5 | β sweep | alignment strength vs drift trade-off |
| T6 | PII in pairs | removed |

## 14. Results, Limitations, Improvements
**Results:** DPO improves preference win-rate more simply than RLHF. **Limitations:** preference-data quality/bias dominates; reward hacking; β sensitivity. **Improvements:** RLHF comparison, better preference collection, eval integration (#40).

## 15. Conclusion & References
Simple, stable preference alignment with bias + reward-hacking guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: SFT base #19/#21; eval/judge #40.
