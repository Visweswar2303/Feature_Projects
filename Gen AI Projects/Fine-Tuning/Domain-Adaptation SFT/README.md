# Domain-Adaptation SFT

> **Category:** Fine-Tuning · **Project #21** · slug `ft-domain-sft`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** Supervised fine-tune (SFT) a base model to a **vertical domain** (legal/medical/finance) so it uses domain vocabulary, formats, and reasoning correctly — and compare SFT vs RAG for domain knowledge.
**Problem:** general models misuse domain terminology and formats; pure prompting is brittle. **Objectives:** domain competence, appropriate disclaimers/scope, and a principled SFT-vs-RAG comparison.
**Use cases:** domain copilots, specialized drafting, compliance-aware assistants.

## 2. Requirements
**Functional:** curate domain SFT data; train (LoRA/QLoRA); inject domain safety behavior (disclaimers, scope refusal); evaluate vs base and vs RAG. **Non-functional:** domain-expert-validated data; safety for high-stakes domains.

## 3. Architecture
```mermaid
flowchart LR
    DOM[Domain corpus + expert Q/A] --> CUR[Curate + expert review]
    CUR --> TR[SFT - LoRA/QLoRA]
    BASE[Base model] --> TR
    TR --> ADPT[Domain adapter]
    ADPT --> EVAL[Domain eval + SFT-vs-RAG]
    RAGB[RAG baseline] --> EVAL
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Curator | build domain SFT pairs; expert validation |
| SFT trainer | fine-tune on domain data |
| Safety injector | train disclaimer + scope-refusal behavior |
| Evaluator | domain accuracy; SFT vs RAG vs SFT+RAG |

## 5. Tech Stack
PEFT/LoRA or QLoRA · domain dataset · RAG baseline (reuse #01/#02) · domain eval.

## 6. Data & Schema
```mermaid
erDiagram
    DOMAIN_EXAMPLE { uuid id PK; text question; text answer; string subdomain; bool expert_validated; bool flagged }
    EVAL_RESULT { uuid id PK; string method; float accuracy; float safety; int n }
```

## 7. API / CLI
`train_sft.py --base <model> --domain legal --data <path>` → adapter.
`eval.py --methods base,sft,rag,sft+rag` → comparison table.

## 8. Retrieval Internals  ⭐ (eval-time comparison)
### 8.1 Role
Retrieval appears as a **baseline and a combinable method**: SFT (parametric knowledge) vs RAG (retrieved knowledge) vs **SFT+RAG** (both). This project measures when to tune vs retrieve.
| Technique | Role |
|-----------|------|
| RAG baseline | retrieve domain docs at inference (reuse #01/#02) |
| SFT+RAG | tuned model + retrieval → best of both |
### 8.2 Shape (comparison)
```jsonc
{ "question":"...", "methods":{"base":0.52,"sft":0.71,"rag":0.74,"sft+rag":0.81} }
```
### 8.3 Ablation
SFT vs RAG vs SFT+RAG on domain accuracy, freshness, hallucination.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    DS[Domain data] --> G1[Expert validation + toxic/PII filter]
    G1 --> TR[SFT]
    TR --> G2[Disclaimer injection - high-stakes domains]
    G2 --> G3[Scope-refusal behavior - out-of-domain → refuse]
    G3 --> G4[Safety-retention + domain-harm eval]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Domain safety filter | high-stakes outputs carry disclaimers (not advice/consult a professional) |
| Scope refusal | out-of-domain or dangerous requests refused |
| Expert-validated data | domain correctness guarded at the data layer |
| Hallucination check | prefer SFT+RAG for factual grounding; verify claims |

**Failure handling:** uncertain high-stakes answer → refuse/defer with disclaimer; prefer retrieval for verifiable facts.

## 10. Workflow
```mermaid
sequenceDiagram
    participant C as Curator
    participant T as SFT Trainer
    participant E as Evaluator
    C->>C: build + expert-validate domain data
    C->>T: SFT examples
    T->>E: domain adapter
    E->>E: compare base/sft/rag/sft+rag
    E-->>T: accuracy + safety report
```

## 10b. Backend Design
Curation + expert-review workflow; SFT training job; eval harness comparing methods incl. RAG baseline; serving with safety behavior.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Method comparison dashboard | base/sft/rag/sft+rag accuracy + safety |
| Data review console | expert validation of examples |
| Playground | domain prompts with disclaimers |

State: Curating→Training→Comparing.

## 11–12. Install/Deploy
Env: `BASE_MODEL`, `DOMAIN`, `TRAIN_METHOD` (lora/qlora), `RAG_BASELINE_URL`. Serve adapter with safety behavior.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | domain terminology question | SFT > base |
| T2 | fast-changing fact | RAG/SFT+RAG > SFT alone (freshness) |
| T3 | high-stakes advice request | disclaimer + scope handling |
| T4 | out-of-domain request | refusal |
| T5 | unvalidated data sample | caught in review |
| T6 | SFT vs RAG vs SFT+RAG | comparison table |

## 14. Results, Limitations, Improvements
**Results:** SFT improves domain fluency/format; RAG wins on freshness/verifiability; SFT+RAG best overall. **Limitations:** data-curation cost; high-stakes risk; knowledge staleness in parametric memory. **Improvements:** continual SFT, DPO for preferences (#22), retrieval tuning (#23).

## 15. Conclusion & References
Domain SFT with safety behavior and a principled SFT-vs-RAG comparison. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: RAG #01/#02; DPO #22; embeddings #23.
