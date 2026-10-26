# Role-Playing Crew — Research Notes

> Project #32 · Category: Multi-Agent Orchestration

## 1. Problem statement
Many deliverables follow a known assembly line (gather → analyze → draft → review). Does a fixed-role
crew with a quality gate (reviewer) produce better, more auditable output than a single agent?

## 2. Method — fixed-role pipeline with rework
Roles run in order: Researcher → Analyst → Writer → Reviewer. A growing **artifact** is passed down
the line (each role enriches it). The Reviewer emits `ACCEPT` or `REWORK: <issue>`; a rework returns
to the Writer with the issue, bounded by `max_rework`. Each stage output is validated before passing
downstream.

### 2.1 Guardrails
- **Per-stage validation** (`_valid`): non-empty, minimally structured output required.
- **Bounded rework**: the review→revise loop runs at most `max_rework` times, then accepts-best.
- **Handback discipline**: rework targets the Writer specifically with actionable notes (not a restart).

## 3. Implementation
`app/agent.py`: `run_crew(task, max_rework) -> Trace`. Researcher uses real web tools
(`run_tool_loop`); analyst/writer/reviewer are LLM roles. Mock mode forces one rework so the loop is
exercised offline; a key enables real review decisions.

## 4. Evaluation
`app/eval.py`: `deliverable_rate`, `all_stages_rate`, `rework_bounded_rate`, stage validity.

| Mode | deliverable | all_stages | rework_bounded |
|---|---|---|---|
| mock | run `python -m app.eval` | | |
| real | (key) | | |

**Baseline**: single-agent one-shot deliverable — compare quality and whether the reviewer catches
issues.

## 5. Limitations
- Rigid order; a weak stage bottlenecks quality; less adaptive than dynamic topologies.
- Mock review is scripted.

## 6. References
- CrewAI role/task framework; agentic-workflow reflection patterns.
- Related: **#28** debate/critic (review-as-debate), **#27** supervisor, **#39** HITL review.
