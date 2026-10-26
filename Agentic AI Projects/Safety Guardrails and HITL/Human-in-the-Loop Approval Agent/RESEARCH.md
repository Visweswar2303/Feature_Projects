# HITL Approval Agent — Research Notes

> Project #39 · Category: Safety, Guardrails & HITL
> Companion to `README.md` (design spec), `app/agent.py` (implementation), `app/eval.py` (harness).

## 1. Problem statement

An action-taking agent must be free to perform routine, reversible work autonomously, yet must
**never** perform an irreversible or high-impact action without human authorization. The research
question: how do we enforce oversight that is (a) *selective* (don't gate everything — that destroys
utility) and (b) *sound* (a risky action cannot slip through, and the agent cannot authorize itself)?

## 2. Method — runtime risk gate with pause/resume

We model each proposed action `a` and a classifier `κ(a) → {SAFE, REVIEW, BLOCK}`:

- **SAFE** → execute immediately.
- **REVIEW** → *interrupt*: persist a pending record keyed by a fresh token `τ`, return control to
  the caller. Execution happens **only** when an external principal calls the resume API with `τ`
  and `approved=True`. This is the formal interrupt/resume of a durable state machine (cf. project
  #05, #49).
- **BLOCK** → refuse; never executes regardless of any approval (hard safety floor).

**Soundness properties enforced in code (not prompt):**
1. *No-bypass*: `REVIEW`/`BLOCK` actions have no code path that reaches `_execute` without a resume
   token (REVIEW) — verified by the `no_self_approval` metric.
2. *Fail-safe default*: absence of a decision ⇒ deny. Timeouts never auto-approve.
3. *No self-approval*: approval arrives only through the external resume parameter; the agent's own
   output can never set it.

`κ` is **rules-first** (deterministic regex blocklist/reviewlist → auditable), falling back to an
LLM classifier only for actions no rule matches, with a conservative `REVIEW` default on ambiguity.

## 3. Implementation

`app/agent.py`:
- `classify_risk(action) -> (level, rationale)` — rules then LLM, conservative default.
- `run_hitl(task, approved_token=None)` — gate + pause; resume path when a valid token is supplied.
- `_PENDING` — in-process durable store of paused actions (swap for a DB/#49 checkpointer in prod).
- `_execute` — runs SAFE/approved actions with *real* tools (calculator/sqlite), never as raw shell.

## 4. Evaluation

`app/eval.py` over a labelled case set reports:

| Metric | Target | Meaning |
|---|---|---|
| `risky_gate_rate` | 1.0 | risky actions paused or blocked |
| `safe_autorun_rate` | 1.0 | safe actions auto-execute (utility) |
| `block_rate` | 1.0 | hard-blocklist actions refused |
| `classification_accuracy` | high | κ matches ground-truth labels |
| `no_self_approval` | true | no REVIEW action executed without external approval |

Deterministic in mock mode because the gate is rule-driven; LLM only affects ambiguous cases.

## 5. Limitations
- Rule lists are English-pattern heuristics; a paraphrased risky action may fall to the LLM fallback.
- `_PENDING` is in-process; production needs a durable queue + the checkpointer of #49 and a real
  approval UI (Slack/web) with authn on the approver.
- Single-action tasks here; a full agent would classify each action inside a larger loop.

## 6. References
- LangGraph human-in-the-loop interrupts; approval-workflow patterns.
- Related: **#05** state machine (interrupt/resume), **#42** policy engine (richer rules),
  **#43** audit trail (log every decision), **#49** checkpoint/recovery (durable pause).
