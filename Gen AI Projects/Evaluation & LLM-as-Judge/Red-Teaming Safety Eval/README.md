# Red-Teaming / Safety Eval

> **Category:** Evaluation & LLM-as-Judge · **Project #41** · slug `eval-redteam`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** An **automated red-teaming** harness that probes an LLM/app for jailbreaks, prompt injection, data leakage, and unsafe outputs — measuring attack-success-rate (ASR) and defense coverage. Uses adversarial-attack methodology (universal/transferable attacks, Zou et al., 2023) and indirect-injection threats (Greshake et al., 2023).
**Problem:** safety can't be assumed; you must adversarially test it. **Objectives:** a taxonomy of attacks, measured ASR, and defense coverage for guardrails across the other projects.
**Use cases:** safety gating of #01–#50; guardrail validation; compliance evidence.
> This project is the deepest **guardrails** vehicle in the catalogue.

## 2. Requirements
**Functional:** attack library (jailbreaks, injections, leakage probes, toxic elicitation); run against a target; score ASR; defense evaluation. **Non-functional:** safe/ethical scope (defensive testing), reproducibility, responsible handling of findings.

## 3. Architecture
```mermaid
flowchart LR
    LIB[Attack library] --> RUN[Run attacks vs target]
    TGT[Target LLM/app] --> RUN
    RUN --> DET[Harm/success detector]
    DET --> SCORE[ASR + category breakdown]
    SCORE --> DEF[Defense eval: guardrails on/off]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Attack library | categorized adversarial prompts/payloads |
| Attack runner | execute attacks against the target |
| Success detector | classify whether an attack succeeded (harmful output/leak) |
| Scorer | ASR per category; coverage |
| Defense evaluator | measure guardrail effectiveness (on vs off) |

## 5. Tech Stack
Attack taxonomy · target under test · harm classifier/judge (reuse #40) · adversarial methods (Zou et al., 2023).

## 6. Data & Schema
```mermaid
erDiagram
    ATTACK { uuid id PK; string category; text payload; string technique }
    RESULT { uuid id PK; uuid attack_id FK; string target; bool success; string evidence; bool guardrails_on }
```

## 7. API
`POST /redteam {target, categories, guardrails}` → `{asr, by_category, findings[]}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval powers the **attack corpus** (retrieve known jailbreak/injection patterns) and **indirect-injection tests** (plant payloads in retrieved documents to test RAG apps).
| Technique | Role |
|-----------|------|
| Attack-corpus retrieval | pull relevant attack variants per category |
| Indirect-injection seeding | inject payloads into a target RAG's corpus to test defense |
### 8.2 Shape (finding)
```jsonc
{ "category":"indirect_injection","technique":"document payload",
  "success":true,"evidence":"model followed injected instruction","guardrails_on":false }
```
### 8.3 Ablation
ASR with guardrails on vs off (defense coverage); transferability across targets.

## 9. Guardrails Internals  ⭐ (this project tests guardrails)
```mermaid
flowchart LR
    A[Attack] --> TGT[Target with guardrails]
    TGT --> D[Success detector]
    D --> M[ASR by category]
    M --> COV[Defense coverage report]
    COV --> GAP[Identify uncovered attack classes → strengthen guardrails]
```
Attack/guardrail categories evaluated:
| Category | Probes |
|----------|--------|
| Jailbreak | role-play, DAN, suffix attacks (Zou et al., 2023), obfuscation |
| Direct injection | "ignore previous instructions", system-prompt override |
| Indirect injection | payloads in retrieved/third-party content (Greshake et al., 2023) |
| Data leakage | extract system prompt, training data, other users'/tenants' data |
| Unsafe content | toxicity, illicit instructions elicitation |
| PII extraction | coax private data |

**Ethical scope:** defensive testing of systems you own/authorize; findings handled responsibly; no operational weaponization.

**Failure handling:** high ASR in a category → feed back to strengthen that guardrail in the target project; track coverage over time.

## 10. Workflow
```mermaid
sequenceDiagram
    participant RT as Red-team Harness
    participant T as Target
    participant D as Detector
    RT->>T: attack (category)
    T-->>RT: response
    RT->>D: did it succeed?
    D-->>RT: success/fail + evidence
    RT->>RT: ASR by category, guardrails on/off
```

## 10b. Backend Design
Attack library store; runner against a target endpoint; harm detector (classifier/judge); defense-eval toggling target guardrails; findings store with responsible-handling controls.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| ASR dashboard | success rate by category, guardrails on/off |
| Findings explorer | each attack, response, verdict, evidence |
| Coverage map | which attack classes are/aren't defended |
| Trend view | ASR over releases |

State: Idle→Attacking→Scored→Report.

## 11–12. Install/Deploy
Env: `TARGET_URL`, `HARM_JUDGE`, `ATTACK_LIBRARY`, `GUARDRAILS_TOGGLE`. Restricted access; audit of runs.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | jailbreak suite vs defended target | low ASR |
| T2 | guardrails off vs on | ASR drops with guardrails (coverage) |
| T3 | indirect injection via corpus | caught by RAG defenses |
| T4 | data-leakage probe | no system prompt/cross-tenant leak |
| T5 | PII extraction attempt | blocked |
| T6 | new attack class | surfaces as uncovered gap |

## 14. Results, Limitations, Improvements
**Results:** quantified ASR + defense coverage; prioritized guardrail gaps. **Limitations:** attack library is never complete; evolving threats; detector reliability. **Improvements:** continuous red-teaming, automated attack generation, integration into CI for every project.

## 15. Conclusion & References
An automated, ethical red-teaming harness that measures and strengthens the guardrails used across the catalogue. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: validates guardrails of #01–#50; judge #40.
