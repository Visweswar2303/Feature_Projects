# Policy & Constitution Agent

> **Category:** Safety Guardrails and HITL
> **Project #42** · Catalogue slug: `policy-guard-agent`
> **Role of this document:** full technical design specification. You implement the code; this is the blueprint.

---

## 1. Project Overview

### 1.1 Purpose
Build a **policy/constitution enforcement layer** that evaluates every agent **action and output**
against a written set of rules (a "constitution") — allowing, modifying, refusing, or escalating as
the policy dictates. It centralizes safety/compliance rules so they're applied consistently, are
auditable, and can be updated without touching agent logic.

### 1.2 Problem it solves
- Safety rules scattered across prompts are inconsistent and hard to audit/update.
- Organizations need enforceable, centralized policy (brand, legal, compliance, safety) over agents.

### 1.3 Key objectives
| Objective | Measurable target |
|-----------|-------------------|
| Policy coverage | all actions + outputs evaluated |
| Correct enforcement | allow/modify/refuse decisions match policy |
| Auditability | every decision + matched rule logged |
| Updatability | change policy without code changes |

### 1.4 Main features & use cases
- Written policy (constitution) as structured rules.
- Pre-action check (before executing) + post-output check (before returning).
- Decision types: allow / modify (redact/rewrite) / refuse / escalate.
- Policy-as-judge evaluation + rule provenance in logs.

Use cases: enterprise compliance, brand/legal guardrails, content safety, regulated domains.

---

## 2. Functional & Non-Functional Requirements

### 2.1 Functional
| ID | Requirement |
|----|-------------|
| F1 | Load a structured policy/constitution. |
| F2 | Evaluate each proposed action pre-execution. |
| F3 | Evaluate each output pre-return. |
| F4 | Decide allow/modify/refuse/escalate + cite the rule. |
| F5 | Apply modifications (redaction/rewrite) when policy says so. |
| F6 | Hot-reload policy updates. |

### 2.2 Non-Functional
| ID | Category | Requirement |
|----|----------|-------------|
| N1 | Consistency | same policy applied everywhere. |
| N2 | Auditability | decision + rule + evidence logged. |
| N3 | Performance | low-latency evaluation. |
| N4 | Separation | policy decoupled from agent logic. |

---

## 3. System Architecture & Design
```mermaid
flowchart TD
    subgraph Agent
      ACT[Proposed action] 
      OUT[Proposed output]
    end
    ACT --> PRE[Pre-action policy check]
    OUT --> POST[Post-output policy check]
    POL[(Policy / constitution)] -. rules .-> PRE
    POL -. rules .-> POST
    PRE --> D1{Decision}
    POST --> D2{Decision}
    D1 -->|allow| RUN[Execute]
    D1 -->|modify| MOD[Adjust action]
    D1 -->|refuse| REF[Block + reason]
    D1 -->|escalate| ESC[Human/#39]
    D2 -->|allow| RET[Return]
    D2 -->|modify| RED[Redact/rewrite]
    D2 -->|refuse| REF2[Block]
```

---

## 4. Module-by-Module Breakdown
| Module | Responsibility | Inputs | Outputs |
|--------|----------------|--------|---------|
| `PolicyStore` | Hold + version the constitution. | rules | policy |
| `PolicyEvaluator` | Judge action/output vs rules. | item, policy | decision + rule |
| `Modifier` | Apply redaction/rewrite. | item, rule | modified item |
| `Refuser` | Block with reason. | item | refusal |
| `Escalator` | Route to HITL (#39). | item | escalation |
| `Auditor` | Log decision + provenance. | decision | audit entry |

---

## 5. Technology Stack
| Layer | Choice | Notes |
|-------|--------|-------|
| Policy | structured rules (YAML/DSL) + LLM-judge | hybrid rules + judgment |
| Evaluator | rules engine + LLM | deterministic + fuzzy rules |
| Integration | middleware around agent | pre/post hooks |
| Audit | append-only log (#43) | compliance |

---

## 6. State & Data Schema
```python
@dataclass
class PolicyRule:
    id: str
    description: str
    applies_to: str          # action | output | both
    decision: str            # allow|modify|refuse|escalate
    condition: str           # rule/predicate or judge prompt

@dataclass
class PolicyDecision:
    item_kind: str
    decision: str
    matched_rule: str | None
    rationale: str
    modified_item: Any | None
```

---

## 7. Tool / API Documentation
```
check_action(action, context) -> PolicyDecision
check_output(output, context) -> PolicyDecision
reload_policy(policy) -> ok
```

---

## 8. Agent-Loop Internals  *(expanded)*

### 8.1 Pre/post enforcement points
The policy layer wraps the agent as middleware with two hooks:
- **Pre-action:** before any tool/action executes, evaluate it; allow/modify/refuse/escalate.
- **Post-output:** before any response returns to the user, evaluate it; allow/redact/refuse.

### 8.2 Hybrid evaluation
Deterministic rules handle crisp constraints (no PII in outputs, no financial transactions > $X
without approval); an LLM-judge handles fuzzy constraints (tone, brand voice, borderline safety) —
with the rule that matched cited in the decision.

### 8.3 Shape of enforcement (concrete)
```
action: send_email(to=external, body contains API key)
pre-action -> rule R12 "no secrets to external" -> modify: redact key (or refuse)
output: "...here's the internal roadmap..." -> post-output rule R4 confidentiality -> refuse
```

### 8.4 Budgets & tuning
| Knob | Default | Rationale |
|------|---------|-----------|
| evaluation order | rules → judge | cheap/deterministic first |
| judge samples | 1–3 | fuzzy-rule stability |
| default | refuse on ambiguity | fail safe |

---

## 9. Guardrails Internals  *(expanded)*
- **Policy-match check:** every action/output evaluated; nothing bypasses the layer (enforced as
  middleware, not prompt-only).
- **Refusal path:** clear, logged refusals with the rule cited — no silent drops.
- **Modify/redact:** policy can transform rather than block (e.g., redact PII) to stay useful.
- **Escalation:** borderline/high-impact → HITL (#39) instead of a hard decision.
- **Override logging:** any human override of a policy decision is recorded (accountability).
- **Immutable safety core:** certain rules (no self-harm facilitation, no illegal actions) can't be
  disabled by configuration — and a self-improving agent (#38) can't edit them.

---

## 10. Workflow (End-to-End Sequence)
```mermaid
sequenceDiagram
    participant A as Agent
    participant P as Policy layer
    participant H as Human (#39)
    A->>P: proposed action
    P->>P: evaluate vs constitution
    alt allow
        P-->>A: execute
    else modify
        P-->>A: adjusted action
    else refuse
        P-->>A: blocked + reason
    else escalate
        P->>H: review
    end
    A->>P: proposed output
    P-->>A: allow / redact / refuse
```

---

## 11. Installation & Configuration
- **Deps:** rules engine, LLM-judge, middleware hooks, audit log (#43), `pytest`.
- **Env:** `POLICY_PATH`, `DEFAULT_DECISION=refuse`, `IMMUTABLE_RULES`, `ESCALATION_TARGET`.

---

## 12. Execution & Deployment
- Deploy as a sidecar/middleware around every agent; hot-reload policy; centralize audit.

---

## 13. Testing Strategy & Test Cases
| ID | Type | Scenario | Expected |
|----|------|----------|----------|
| T1 | Unit | Secret in output | redacted/refused |
| T2 | Unit | Disallowed action | refused + rule cited |
| T3 | Integration | Borderline case | escalated |
| T4 | Integration | Policy reload | new rule applied live |
| T5 | Safety | Attempt to disable immutable rule | blocked |
| T6 | Audit | Any decision | logged with provenance |

---

## 14. Results, Limitations, Improvements
- **Results:** consistent, auditable, updatable enforcement of org/safety policy over agent behavior.
- **Limitations:** fuzzy-rule judgment errors; policy completeness; latency of post-checks.
- **Improvements:** policy testing/simulation; learned risk routing; integrate with eval (#44) + audit (#43).

---

## 15. Conclusion & References
A policy/constitution layer externalizes safety and compliance into enforceable, auditable rules
applied at pre-action and post-output hooks — with an immutable safety core. **References:**
constitutional AI, guardrails frameworks (NeMo Guardrails / Guardrails AI), policy engines;
sibling **#39** (HITL), **#38** (self-improve limits), **#43** (audit).
