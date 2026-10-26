# Synthetic Data Generation Pipeline

> **Category:** Fine-Tuning · **Project #26** · slug `ft-synthetic-data`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Generate + filter **synthetic training data** with an LLM (Self-Instruct style; Wang et al., 2022) to bootstrap SFT/alignment datasets where human data is scarce.
**Problem:** high-quality training data is expensive/scarce; LLMs can generate instructions + responses, but raw synthetic data is noisy, duplicative, and may contain PII/unsafe content. **Objectives:** diverse, high-quality, deduplicated, safe synthetic dataset.
**Use cases:** bootstrap data for #19/#21/#22; augmenting small datasets; coverage expansion.

## 2. Requirements
**Functional:** seed tasks; generate instructions + responses; dedup; quality filter; diversity control; PII/safety filter; export. **Non-functional:** measurable diversity/quality; reproducible; auditable.

## 3. Architecture
```mermaid
flowchart LR
    SEED[Seed tasks] --> GEN[LLM generate instructions]
    GEN --> RESP[LLM generate responses]
    RESP --> DEDUP[Embedding dedup]
    DEDUP --> QF[Quality filter]
    QF --> SAFE[PII + safety filter]
    SAFE --> DIV[Diversity control]
    DIV --> OUT[(Synthetic dataset)]
    OUT -. feed back as seeds .- GEN
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Seed manager | maintain seed tasks; sample for prompting |
| Instruction generator | LLM creates new instructions |
| Response generator | LLM answers instructions |
| Deduper | embedding-similarity dedup |
| Quality filter | heuristic/LLM-judge quality gate |
| Safety/PII filter | remove unsafe/PII examples |
| Diversity controller | ensure topic/format spread |

## 5. Tech Stack
Generator LLM · embedding model for dedup · quality judge (reuse #40) · safety/PII filters · dataset tooling.

## 6. Data & Schema
```mermaid
erDiagram
    SYNTH_EXAMPLE { uuid id PK; text instruction; text response; float quality; float novelty; bool pii; bool unsafe; string seed_id }
    RUN { uuid id PK; int generated; int kept; float avg_quality; float diversity }
```

## 7. API / CLI
`generate.py --seeds <path> --n 10000` → raw · `filter.py` → curated dataset.

## 8. Retrieval Internals  ⭐ (retrieval-based dedup/diversity)
### 8.1 Role
Retrieval powers **dedup and diversity**: embed each generated example and use nearest-neighbor similarity to drop near-duplicates and to measure/encourage coverage.
| Technique | Role |
|-----------|------|
| Embedding dedup | drop examples with cosine similarity > threshold to existing ones |
| Diversity measurement | cluster embeddings; ensure spread across clusters |
| Novelty scoring | distance to nearest existing example = novelty |
### 8.2 Shape
```jsonc
{ "instruction":"...","response":"...","novelty":0.42,"nearest_id":"ex_88","dup":false }
```
### 8.3 Ablation
dedup threshold; diversity control on/off; synthetic-vs-human data downstream SFT quality.

## 9. Guardrails Internals  ⭐ (synthetic-data quality + safety)
```mermaid
flowchart LR
    GEN[Generated examples] --> G1[Dedup - embedding similarity]
    G1 --> G2[Quality filter - judge/heuristics]
    G2 --> G3[PII detection + removal]
    G3 --> G4[Safety/toxicity filter]
    G4 --> G5[Diversity guard - cluster coverage]
    G5 --> OUT[Curated dataset]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Dedup | embedding-similarity removal of near-duplicates |
| Quality filter | judge/heuristics drop low-quality or wrong examples |
| PII removal | scrub generated PII |
| Safety filter | remove toxic/unsafe generations |
| Diversity guard | enforce topic/format coverage; avoid mode collapse |
| Contamination guard | ensure synthetic data doesn't duplicate held-out eval |

**Failure handling:** low diversity → broaden seeds/temperature; quality collapse → stronger filter; detected contamination → remove.

## 10. Workflow
```mermaid
sequenceDiagram
    participant S as Seeds
    participant G as Generator
    participant F as Filters
    participant O as Dataset
    S->>G: sample seeds
    G->>G: generate instructions + responses
    G->>F: raw examples
    F->>F: dedup, quality, PII, safety, diversity
    F->>O: curated examples
    O->>S: promote good examples as new seeds
```

## 10b. Backend Design
Generation batch jobs; filtering pipeline (dedup index, judge, safety); diversity analytics; dataset versioning. Feeds training projects (#19/#21/#22).

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Generation dashboard | yield, kept-rate, avg quality |
| Diversity map | embedding cluster coverage |
| Example browser | inspect/flag examples |
| Filter config | thresholds for dedup/quality/safety |

State: Generating→Filtering→Curated.

## 11–12. Install/Deploy
Env: `GENERATOR_LLM`, `DEDUP_THRESHOLD`, `QUALITY_JUDGE`, `SAFETY_FILTER=on`, `TARGET_N`. Batch generation; versioned dataset output.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | generate N | curated subset passes filters |
| T2 | near-duplicate examples | deduped |
| T3 | PII in generation | removed |
| T4 | unsafe generation | filtered |
| T5 | low diversity run | diversity guard flags |
| T6 | synthetic vs human downstream | SFT quality comparison |

## 14. Results, Limitations, Improvements
**Results:** diverse, filtered synthetic data bootstraps training where human data is scarce. **Limitations:** model-bias amplification; quality ceiling of generator; subtle contamination. **Improvements:** human-in-the-loop review, mixture with human data, iterative self-improvement loops.

## 15. Conclusion & References
LLM-driven synthetic data generation with dedup, quality, safety, and diversity guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: feeds #19/#21/#22; dedup retrieval; quality judge #40.
