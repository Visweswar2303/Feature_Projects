# Regression & Drift Eval

> **Category:** Evaluation & LLM-as-Judge · **Project #42** · slug `eval-regression`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A **golden-dataset regression + drift** system that detects quality regressions when model, prompt, or pipeline versions change — gating deployments (holistic, multi-metric evaluation; Liang et al., 2023).
**Problem:** silent regressions ship when you swap a model or edit a prompt; provider models drift over time. **Objectives:** catch regressions pre-deploy; detect drift over time; alert.
**Use cases:** CI gate for all projects; monitoring deployed LLM apps; version comparison.

## 2. Requirements
**Functional:** maintain golden sets; run each version; compare metrics vs baseline; threshold alerts; drift tracking over time. **Non-functional:** deterministic, flaky-test handling, low false-alarm rate.

## 3. Architecture
```mermaid
flowchart LR
    GOLD[Golden dataset] --> RUN[Run version under test]
    BASE[(Baseline metrics)] --> CMP[Compare]
    RUN --> CMP
    CMP --> ALERT{Regression?}
    ALERT -->|yes| BLOCK[Fail CI / alert]
    ALERT -->|no| PASS[Pass + update trend]
    PASS --> DRIFT[Drift tracker over time]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Golden set manager | curated, stable eval cases + expected outcomes |
| Runner | execute version under test |
| Comparator | metrics vs baseline, with tolerance |
| Alerting | threshold breach → fail/notify |
| Drift tracker | longitudinal metric monitoring |
| Flaky detector | distinguish noise from real regression |

## 5. Tech Stack
Eval harness (reuse #39/#40) · metrics store · CI integration · time-series for drift.

## 6. Data & Schema
```mermaid
erDiagram
    GOLDEN_CASE { uuid id PK; text input; jsonb expected; string suite }
    RUN_METRIC { uuid id PK; string version; string metric; float value; timestamp ts }
    BASELINE { string metric PK; float value; float tolerance }
```

## 7. API
`POST /regression {version, suite}` → `{pass, deltas[], regressions[]}` · `GET /drift?metric=` → time series.

## 8. Retrieval Internals  ⭐
### 8.1 Role
For RAG targets, regression includes **retrieval consistency**: does the same query retrieve the same gold chunks across versions? Retrieval drift is a key regression signal.
| Technique | Role |
|-----------|------|
| Retrieval-consistency check | compare retrieved sets across versions |
| Golden-retrieval set | fixed queries with expected top-k |
### 8.2 Shape
```jsonc
{ "query":"...","baseline_topk":["c1","c2"],"current_topk":["c1","c9"],"retrieval_drift":0.5 }
```
### 8.3 Ablation
metric tolerance tuning; drift-window size; flaky-rerun policy.

## 9. Guardrails Internals  ⭐ (deployment safety)
```mermaid
flowchart LR
    V[New version] --> G1[Run golden suite]
    G1 --> G2[Compare vs baseline w/ tolerance]
    G2 --> G3[Flaky detection - rerun borderline]
    G3 --> G4{Regression beyond tolerance?}
    G4 -->|yes| BLOCK[Block deploy + alert]
    G4 -->|no| PASS[Allow + update trend]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Regression gate | metric drop beyond tolerance blocks deploy |
| Flaky-test handling | rerun borderline cases; require stable failure |
| Drift alerting | longitudinal degradation triggers investigation |
| Determinism | fixed seeds/prompts to avoid false alarms |

**Failure handling:** real regression → block + report deltas; flaky → rerun; drift → alert, don't auto-block.

## 10. Workflow
```mermaid
sequenceDiagram
    participant CI
    participant R as Regression Eval
    participant S as Baseline store
    CI->>R: evaluate(version)
    R->>S: load baseline
    R->>R: run golden suite + compare
    alt regression
      R-->>CI: FAIL (deltas)
    else ok
      R->>S: update trend
      R-->>CI: PASS
    end
```

## 10b. Backend Design
Golden-set store + runner + comparator; baseline + tolerance config; flaky handling (reruns); drift time-series; CI gate endpoint; alerting hooks.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Regression report | metric deltas vs baseline, pass/fail |
| Drift charts | metric trends over time/versions |
| Golden-set manager | curate cases |
| Alert log | regressions/drift events |

State: Idle→Evaluating→Pass/Fail.

## 11–12. Install/Deploy
Env: `GOLDEN_SET_URL`, `BASELINE_STORE`, `TOLERANCES`, `FLAKY_RERUNS`. CI integration + alerting.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | improved version | pass, positive deltas |
| T2 | regressed version | fail, regression flagged |
| T3 | retrieval set changes | retrieval-drift flagged |
| T4 | flaky borderline case | rerun, not falsely failed |
| T5 | gradual provider drift | drift alert over time |
| T6 | re-run same version | deterministic result |

## 14. Results, Limitations, Improvements
**Results:** catches regressions pre-deploy + surfaces drift, enabling safe iteration. **Limitations:** golden-set coverage; tolerance tuning; flakiness. **Improvements:** auto-expanding golden sets, anomaly detection on drift, per-metric gates.

## 15. Conclusion & References
Regression + drift evaluation as a deployment-safety gate across the catalogue. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: reuses #39/#40; gates #01–#50.
