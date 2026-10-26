# Debate / Critic Multi-Agent

> **Category:** Multi-Agent Systems · **Project #36** · slug `ma-debate`
> Full technical design specification. You implement; this is the blueprint.

## 1. Project Overview
**Purpose:** A **generator–critic debate** system where agents argue/critique each other to converge on a better, more grounded answer — leveraging role-playing cooperative agents (CAMEL; Li et al., 2023).
**Problem:** a single agent doesn't catch its own errors; adversarial critique surfaces flaws and improves factuality. **Objectives:** higher answer quality/faithfulness via structured critique, with convergence control.
**Use cases:** fact-checking, reasoning-heavy QA, answer refinement.

## 2. Requirements
**Functional:** generator produces answer; critic challenges with evidence; iterate; judge/aggregate final. **Non-functional:** convergence/round limits, critic-grounding (no baseless critique), evidence retrieval.

## 3. Architecture
```mermaid
flowchart TD
    Q[Question] --> GEN[Generator agent]
    GEN --> CRIT[Critic agent - challenge + evidence]
    CRIT --> REV[Generator revises]
    REV --> CONV{Converged?}
    CONV -->|no| CRIT
    CONV -->|yes| JUDGE[Judge/finalize]
    JUDGE --> OUT[Answer]
```

## 4. Module-by-Module
| Module | Responsibility |
|--------|----------------|
| Generator | produce/revise answer |
| Critic | find flaws, demand evidence |
| Evidence retriever | ground both sides |
| Convergence detector | decide when to stop |
| Judge | finalize best answer |

## 5. Tech Stack
LangGraph / CAMEL role-play · retriever for evidence · LLM-judge to finalize.

## 6. Data & Schema
```mermaid
erDiagram
    DEBATE ||--o{ TURN : has
    DEBATE { uuid id PK; text question; text final; int rounds }
    TURN { uuid id PK; uuid debate_id FK; string role; text content; jsonb evidence; int round }
```

## 7. API
`POST /debate {question, max_rounds}` → `{final, rounds, transcript[]}`

## 8. Retrieval Internals  ⭐
### 8.1 Role
Retrieval **grounds both debaters**: critic retrieves counter-evidence; generator retrieves support. Debate quality depends on evidence, not just rhetoric.
| Technique | Role |
|-----------|------|
| Evidence retrieval (both sides) | ground claims + counter-claims |
| Verification retrieval | critic checks generator's citations |
### 8.2 Shape (a turn)
```jsonc
{ "role":"critic","content":"Claim X unsupported","evidence":[{"chunk_id":"c9","contradicts":true}] }
```
### 8.3 Ablation
debate vs single-agent faithfulness; rounds; grounded vs ungrounded critique.

## 9. Guardrails Internals  ⭐
```mermaid
flowchart LR
    Q[Question] --> DEBATE[Generator vs Critic]
    DEBATE --> G1[Critic-grounding guard - critiques need evidence]
    G1 --> G2[Convergence/round limit - prevent endless debate]
    G2 --> G3[Anti-sycophancy - don't just agree]
    G3 --> JUDGE[Judge w/ grounding]
    JUDGE --> G4[Final answer grounding + citation]
```
| Guardrail | Mechanism |
|-----------|-----------|
| Critic-grounding | critiques must cite evidence, not assert |
| Convergence limit | cap rounds; avoid oscillation/cost |
| Anti-sycophancy | penalize premature agreement; require resolution |
| Final grounding | judged answer must be evidence-backed |

**Failure handling:** no convergence → judge picks best-supported; baseless critique → ignored.

## 10. Workflow
```mermaid
sequenceDiagram
    participant G as Generator
    participant C as Critic
    participant J as Judge
    G->>C: answer + citations
    loop rounds
      C->>G: grounded critique
      G->>C: revised answer
    end
    C->>J: transcript
    J-->>G: final grounded answer
```

## 10b. Backend Design
Generator/critic/judge as agents (LangGraph); evidence retriever shared; convergence detector; round governor; grounding enforced at critique and finalization.

## 10c. Frontend Design
| Component | Purpose |
|-----------|---------|
| Debate transcript | generator vs critic turns with evidence |
| Final answer | judged result + citations |
| Convergence indicator | rounds + agreement |

State: Debating→Converging→Finalized.

## 11–12. Install/Deploy
Env: `GEN_MODEL`, `CRITIC_MODEL`, `JUDGE_MODEL`, `MAX_ROUNDS`, `RETRIEVER_URL`.

## 13. Testing & Test Cases
| ID | Input | Expected |
|----|-------|----------|
| T1 | question with a subtle error | critic catches; corrected |
| T2 | debate vs single-agent | better faithfulness |
| T3 | baseless critique | grounding guard ignores |
| T4 | endless disagreement | round limit → judge |
| T5 | sycophantic agreement | anti-sycophancy flags |
| T6 | final answer | grounded + cited |

## 14. Results, Limitations, Improvements
**Results:** structured critique improves faithfulness/quality over single-agent. **Limitations:** cost of multiple agents/rounds; collusion/sycophancy; judge bias. **Improvements:** multiple critics, learned judge (#40), evidence re-ranking.

## 15. Conclusion & References
Generator–critic debate with grounding + convergence guardrails. Verified citations in `RESEARCH_PROPOSAL.md`.

> Cross-refs: judge #40; crew #37; retrieval #02.
