# Semantic Router / Model Cascade

> **Category:** Routing & Optimization · **Project #46** · slug `route-cascade`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Route each query to the **cheapest model that can handle it**, escalating to stronger (costlier) models only when needed — a **model cascade** (FrugalGPT; Chen et al., 2023) plus **semantic routing** by intent.
**Problem:** always using the strongest model is wasteful; many queries are easy. **Objectives:** match top-model quality at a fraction of cost via routing + cascading with confidence gating.
**Use cases:** cost optimization for any LLM app; intent-based routing; tiered serving.

## 2. Requirements
**Functional:** classify query difficulty/intent (semantic router); route to a model tier; cascade/escalate if confidence low; aggregate. **Non-functional:** cost cap, confidence gating, latency awareness.

## 3. Architecture
```mermaid
flowchart LR
    Q[Query] --> IG[Guardrails]
    IG --> ROUTE[Semantic router - embed vs route utterances]
    ROUTE --> TIER{Difficulty/intent}
    TIER -->|easy| CHEAP[Cheap/small model]
    TIER -->|hard| STRONG[Strong model]
    CHEAP --> CONF{Confident?}
    CONF -->|no| STRONG
    CONF -->|yes| OUT[Answer]
    STRONG --> OUT
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Semantic router | embed query; match to route/intent utterances |
| Difficulty classifier | predict needed tier |
| Model tiers | small→large model pool |
| Cascade controller | escalate on low confidence |
| Scorer | answer confidence / verifier |
| Cost tracker | per-query cost accounting |

## 5. Tech Stack
Embedding-based semantic router · model pool (small→large) · verifier/scorer · cascade logic (FrugalGPT; Chen et al., 2023).

## 6. Data & Schema
```mermaid
erDiagram
    ROUTE_UTTERANCE { uuid id PK; string route; text utterance; vector v }
    DECISION { uuid id PK; text query; string tier; bool escalated; float cost; int latency_ms }
```

## 7. API
`POST /ask {query}` → `{answer, tier, escalated, cost}`

## 8. Retrieval Internals  ⭐ (semantic routing is retrieval)
### 8.1 Role
The **router itself is retrieval**: embed the query, find the nearest **route utterances** (examples per route/intent), and route accordingly. Difficulty/intent routing = nearest-neighbor over labeled utterances.
| Technique | Role |
|-----------|------|
| Semantic routing | embed query → nearest route utterances → route |
| Intent clustering | group utterances per route |
| Confidence by margin | distance margin between top routes = routing confidence |
### 8.2 Shape
```jsonc
{ "query":"what's 2+2?","nearest_route":"trivial","margin":0.3,"tier":"cheap" }
```
### 8.3 Ablation
router accuracy; cascade threshold; cost/quality vs always-strong baseline.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Query] --> G1[Confidence gating - low confidence → escalate]
    G1 --> ROUTE[Route to tier]
    ROUTE --> G2[Escalation guard - cap escalations]
    G2 --> G3[Cost cap per query]
    G3 --> G4[Quality floor - verify cheap-model answer]
    G4 --> OUT[Answer]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Confidence gating | low-confidence cheap-model answer → escalate to stronger |
| Escalation cap | bound escalations to control cost/latency |
| Cost cap | per-query budget; refuse/degrade if exceeded |
| Quality floor | verify cheap answers meet a quality bar before returning |

**Failure handling:** cheap model unsure → escalate; budget exceeded → return best-so-far + flag.

## 10. Workflow
```mermaid
sequenceDiagram
    actor U
    participant R as Router
    participant Cheap
    participant Strong
    U->>R: query
    R->>R: semantic route → tier
    alt easy
      R->>Cheap: answer
      Cheap-->>R: answer + confidence
      opt low confidence
        R->>Strong: escalate
        Strong-->>R: answer
      end
    else hard
      R->>Strong: answer
    end
    R-->>U: answer + tier + cost
```

## 10b. Backend Design
Router (embedding NN over route utterances) + model pool + cascade controller + verifier; cost tracking; thresholds configurable; traces per decision.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Query box | input |
| Routing view | chosen tier, whether escalated, cost |
| Cost dashboard | savings vs always-strong |
| Route manager | edit route utterances |

State: Idle→Routing→(Escalating)→Answered.

## 11–12. Install/Deploy
Env: `MODEL_TIERS`, `ROUTE_UTTERANCES`, `ESCALATION_THRESHOLD`, `COST_CAP`. Model pool access.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | trivial query | cheap model, no escalation |
| T2 | hard query | routed/escalated to strong |
| T3 | cheap model unsure | escalates |
| T4 | cost vs always-strong | major cost reduction, similar quality |
| T5 | budget exceeded | capped/flagged |
| T6 | router accuracy | correct tier most of the time |

## 14. Results, Limitations, Improvements
**Results:** cascade + routing approaches top-model quality at large cost savings. **Limitations:** router/classifier errors; escalation latency; verifier reliability. **Improvements:** learned router, semantic cache (#47) in front, per-domain tiers.

## 15. Conclusion & References
Cost-optimizing semantic router + model cascade with confidence + cost guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: cache #47; eval #39/#40.
