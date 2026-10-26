# Distillation / Small-Model

> **Category:** Fine-Tuning · **Project #25** · slug `ft-distillation`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** **Distill** a large "teacher" model's behavior into a small, cheap "student" model — via response/knowledge distillation — to cut inference cost/latency while retaining most quality (DistilBERT-style; Sanh et al., 2019).
**Problem:** large models are expensive to serve; distillation yields a smaller model that approximates them. **Objectives:** small model with most of the teacher's task quality; retained safety.
**Use cases:** on-device/edge, high-QPS low-cost serving, latency-critical paths.

## 2. Requirements
**Functional:** generate teacher outputs; train student to match (soft labels/responses); evaluate quality vs teacher and base. **Non-functional:** student fits target budget; teacher-output filtering; safety retention.

## 3. Architecture
```mermaid
flowchart LR
    T[Teacher model] --> GEN[Generate teacher outputs/logits]
    GEN --> FILT[Filter teacher outputs - quality/safety]
    FILT --> DS[Distillation dataset]
    DS --> TR[Student trainer - match teacher]
    STU[Small student base] --> TR
    TR --> SM[Distilled student]
    SM --> EVAL[Quality vs teacher + safety]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Teacher runner | produce outputs (and logits if available) |
| Output filter | drop low-quality/unsafe teacher outputs |
| Student trainer | response distillation (SFT on teacher outputs) and/or logit matching |
| Evaluator | student vs teacher vs student-base; latency/cost |

## 5. Tech Stack
Teacher LLM · small student base · distillation training (SFT on teacher data / KL on logits) · eval.

## 6. Data & Schema
```mermaid
erDiagram
    DISTIL_EXAMPLE { uuid id PK; text prompt; text teacher_output; jsonb teacher_logits; bool flagged }
    EVAL { uuid id PK; string model; float quality; int latency_ms; float cost }
```

## 7. API / CLI
`generate_teacher.py --teacher <big> --prompts <path>` · `train_student.py --student <small> --data <path>`.

## 8. Retrieval Internals
**N/A at training.** Distillation doesn't retrieve. *Optional:* dedup teacher outputs via embedding similarity (retrieval-based dedup) to improve data diversity; and the distilled student can later serve any RAG project cheaply.

## 9. Guardrails Internals  ⭐ (distillation safety)
```mermaid
flowchart LR
    GEN[Teacher outputs] --> G1[Teacher-output quality filter]
    G1 --> G2[Safety filter - don't distill unsafe behavior]
    G2 --> G3[Dedup/diversity guard]
    G3 --> TR[Train student]
    TR --> G4[Safety-retention eval on student]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Teacher-output filtering | remove low-quality/incorrect/unsafe teacher generations before distilling |
| Safety retention | verify student retains refusals/safety, not just task skill |
| Dedup/diversity | avoid collapsing to repetitive teacher patterns |
| Bias propagation check | ensure teacher biases aren't amplified |

**Failure handling:** unsafe teacher output → excluded; student safety regression → add safety data / adjust mix.

## 10. Workflow
```mermaid
sequenceDiagram
    participant Te as Teacher
    participant F as Filter
    participant St as Student Trainer
    participant E as Evaluator
    Te->>F: outputs/logits
    F->>St: filtered distillation data
    St->>St: train student to match
    St->>E: student model
    E-->>St: quality vs teacher + latency/cost + safety
```

## 10b. Backend Design
Teacher-generation batch job; filtering pipeline; student training; eval comparing quality/latency/cost. Serving the cheap student.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Compare dashboard | student vs teacher quality, latency, cost |
| Data inspector | filtered teacher outputs |
| Playground | student inference |

State: Generating→Filtering→Training→Evaluated.

## 11–12. Install/Deploy
Env: `TEACHER_MODEL`, `STUDENT_MODEL`, `DISTIL_MODE` (response/logit), `SAFETY_FILTER=on`. Serve student.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | task eval | student retains most teacher quality |
| T2 | latency/cost | student much cheaper/faster |
| T3 | unsafe teacher output | filtered out |
| T4 | safety probe on student | retained |
| T5 | response vs logit distillation | compare |
| T6 | diversity | no collapse |

## 14. Results, Limitations, Improvements
**Results:** small student approximates teacher at a fraction of cost/latency. **Limitations:** quality gap on hard tasks; teacher error propagation; safety drift. **Improvements:** combine with LoRA, task-specific distillation, logit-level KD where logits available.

## 15. Conclusion & References
Behavior distillation into a cheap student with teacher-output filtering + safety-retention guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: student serves RAG projects cheaply; LoRA #19; QLoRA #20.
