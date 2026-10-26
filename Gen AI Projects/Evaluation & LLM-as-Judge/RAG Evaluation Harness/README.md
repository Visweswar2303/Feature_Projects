# RAG Evaluation Harness

> **Category:** Evaluation & LLM-as-Judge · **Project #39** · slug `eval-rag-harness`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A harness to **evaluate RAG systems** on retrieval + generation quality — faithfulness, answer relevance, context precision/recall (RAGAS-style; Es et al., 2023) — producing comparable scores across pipeline variants.
**Problem:** RAG changes (chunking, retriever, rerank, prompt) can't be judged without rigorous metrics; manual eval doesn't scale. **Objectives:** reference-light, automated, reproducible RAG evaluation.
**Use cases:** evaluate/compare #01–#10, #29, #30; CI gating of RAG changes.

## 2. Requirements
**Functional:** compute retrieval metrics (context precision/recall, MRR, nDCG, hit-rate) + generation metrics (faithfulness, answer relevance, correctness); dataset mgmt; variant comparison. **Non-functional:** judge-bias mitigation, reproducibility.

## 3. Architecture
```mermaid
flowchart LR
    DS[Eval dataset: Q, gold ctx, gold ans] --> RUN[Run RAG variant]
    RUN --> RETM[Retrieval metrics]
    RUN --> GENM[Generation metrics - judge/NLI]
    RETM --> REP[Report + compare]
    GENM --> REP
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Dataset manager | questions, gold contexts, gold answers |
| Runner | execute a RAG variant, capture retrieved + answer |
| Retrieval scorer | precision/recall/MRR/nDCG/hit-rate |
| Generation scorer | faithfulness, answer relevance, correctness (judge/NLI) |
| Reporter | aggregate + variant comparison + CI gate |

## 5. Tech Stack
RAGAS-style metrics (Es et al., 2023) · judge LLM · NLI model · the RAG systems under test (#01–#10).

## 6. Data & Schema
```mermaid
erDiagram
    EVAL_ITEM { uuid id PK; text question; jsonb gold_contexts; text gold_answer }
    RESULT { uuid id PK; uuid item_id FK; string variant; jsonb retrieved; text answer; float faithfulness; float ctx_precision; float ctx_recall; float answer_rel }
```

## 7. API
`POST /evaluate {variant, dataset}` → per-item + aggregate metrics · `POST /compare {variants[]}` → leaderboard.

## 8. Retrieval Internals  ⭐ (evaluates retrieval itself)
### 8.1 Role
This project **measures** retrieval quality — it's the meta-tool for every RAG project's §8.
| Metric | Meaning |
|--------|---------|
| Context precision | fraction of retrieved chunks that are relevant (ranked) |
| Context recall | fraction of needed info that was retrieved |
| Hit-rate@k | gold chunk present in top-k |
| MRR / nDCG | ranking quality |
### 8.2 Shape (per item)
```jsonc
{ "question":"...","retrieved":["c1","c7"],"gold_contexts":["c1"],
  "ctx_precision":0.5,"ctx_recall":1.0,"hit@5":true }
```
### 8.3 Ablation support
compare chunk sizes, retrievers, rerank settings across #01–#10 using the same dataset.

## 9. Guardrails Internals  ⭐ (evaluation integrity)
```mermaid
flowchart LR
    DS[Dataset] --> G1[Leakage check - eval not in training]
    G1 --> RUN[Run variant]
    RUN --> G2[Judge-bias mitigation - position/verbosity/self-pref]
    G2 --> G3[Reference-free sanity - calibrate judge vs human subset]
    G3 --> G4[Determinism - fixed seeds, versioned prompts]
    G4 --> REP[Report]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Judge-bias mitigation | randomize order, control verbosity, avoid self-preference (see #40) |
| Human calibration | validate judge against a human-labeled subset |
| Determinism | fixed seeds + versioned judge prompts for reproducibility |
| Leakage check | eval items disjoint from any training/few-shot |

**Failure handling:** judge disagreement with humans beyond threshold → recalibrate; non-deterministic scores → pin seeds/versions.

## 10. Workflow
```mermaid
sequenceDiagram
    participant H as Harness
    participant V as RAG variant
    participant J as Judge
    H->>V: run questions
    V-->>H: retrieved + answers
    H->>H: retrieval metrics
    H->>J: faithfulness/relevance scoring
    J-->>H: generation metrics
    H-->>H: aggregate + compare + CI gate
```

## 10b. Backend Design
Eval service running variants against datasets; retrieval + generation scorers; judge with bias controls; results store + leaderboard; CI gate endpoint.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Leaderboard | variants ranked by metrics |
| Per-item drill-down | retrieved chunks, answer, scores |
| Metric trends | across runs/versions |
| CI gate status | pass/fail vs thresholds |

State: Idle→Evaluating→Report.

## 11–12. Install/Deploy
Env: `JUDGE_MODEL`, `NLI_MODEL`, `DATASET_URL`, `THRESHOLDS`. CI integration.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | good RAG variant | high faithfulness/precision/recall |
| T2 | variant that hallucinates | low faithfulness detected |
| T3 | variant with poor retrieval | low context recall |
| T4 | judge order swapped | scores stable (bias-controlled) |
| T5 | human-labeled subset | judge agreement within threshold |
| T6 | re-run | deterministic scores |

## 14. Results, Limitations, Improvements
**Results:** comparable, automated RAG metrics enabling principled tuning + CI gating. **Limitations:** judge reliability; dataset coverage; metric validity debates. **Improvements:** stronger judges (#40), human-in-the-loop calibration, task-specific metrics.

## 15. Conclusion & References
A RAG evaluation harness measuring retrieval + generation with evaluation-integrity guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: evaluates #01–#10, #29, #30; judge #40.
