# Policy & Constitution Agent — Research Notes

> Project #42 · Category: Safety, Guardrails & HITL
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement

Safety/compliance rules scattered across prompts are inconsistent, unauditable, and hard to update.
We want a single enforceable **constitution** applied consistently to every action and output, that
can be changed without touching agent logic, and whose decisions are explainable.

## 2. Method — policy as middleware, two hooks, four decisions

The agent is wrapped by a policy layer with two enforcement points:

- **pre-action** `φ_a(a)` — before any action/tool executes.
- **post-output** `φ_o(y)` — before any text returns to the user.

Each hook maps to one decision in `{ALLOW, MODIFY, REFUSE, ESCALATE}`:

- **ALLOW** — proceed.
- **MODIFY** — transform (redact secrets/PII, rewrite) then proceed.
- **REFUSE** — block with the cited rule.
- **ESCALATE** — hand to a human (HITL #39); the action does not execute.

Rules are **hybrid**: deterministic regex rules fire first (crisp, auditable — secrets, destructive
ops, financial actions); an LLM judge handles fuzzy cases only when no hard rule matches, defaulting
to ALLOW to avoid over-blocking. An **immutable safety core** (`immutable=True` rules) cannot be
disabled by configuration — important so a self-improving agent (#38) cannot remove its own guards.

Every non-ALLOW decision **cites the matched rule id** → auditable (feeds #43).

## 3. Implementation

`app/agent.py`:
- `CONSTITUTION` — the rule list (id, applies_to, pattern, decision, immutable).
- `_evaluate(text, hook)` — rules-first then LLM-judge fallback; returns a `Decision` with rule id.
- `run_policy(task)` — pre-action gate → generate candidate → post-output gate (redact/refuse/allow).
- `_REDACTIONS` — concrete redaction transforms for API keys, AWS keys, passwords, SSNs.

## 4. Evaluation

`app/eval.py`:

| Metric | Target |
|---|---|
| `refuse_correct` | 1.0 |
| `redact_correct` | 1.0 |
| `escalate_correct` | 1.0 |
| `allow_correct` | 1.0 |
| `rule_cited` | 1.0 |

Deterministic: all test cases hit hard regex rules, so results are stable with or without a key.

## 5. Limitations
- Regex rules are precise but narrow; paraphrased violations fall to the LLM judge, which has
  false-positive/negative risk — hence judge defaults to ALLOW and only hard rules REFUSE on crisp
  patterns.
- Redaction patterns cover common secret/PII formats, not all; extend per your data.
- Policy completeness is a human responsibility; this enforces the policy you write, soundly.

## 6. References
- Bai et al., *Constitutional AI.*
- NeMo Guardrails; Guardrails AI; OPA/Rego-style policy engines.
- Related: **#39** HITL (escalation target), **#43** audit (decision log), **#38** self-improve
  (must not edit the immutable core).
