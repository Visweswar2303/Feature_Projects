# Agentic AI Projects — Master Catalogue (50 Projects)

> **Purpose:** Research-grade build catalogue for **agentic AI** — systems where an LLM
> reasons, plans, uses tools, keeps state, and acts over multiple steps toward a goal with
> some degree of autonomy. Each project below becomes its own folder under
> `Agentic AI Projects/<Category>/<Project Name>/` with a full `README.md` containing:
> architecture, module-by-module breakdown, diagrams (Mermaid), DB/state schema, API/tool
> contracts, test cases, **Guardrails Internals**, and **Agent-Loop Internals**
> (control flow, state shape, planning/memory/tool mechanics).
>
> **My role:** design specifications and documentation only — you implement all code.
> **Format:** Markdown + Mermaid, one `README.md` per project folder.
> **Status column:** ☐ = not yet documented, ☑ = deep doc written.

---

## How this catalogue relates to the Gen AI Projects catalogue

The sibling `Gen AI Projects/` catalogue studies **generation mechanisms** (RAG, fine-tuning,
structured output, multimodal). This catalogue studies the **agentic layer that sits on top**:
how a model decides *what to do next*, *when to call a tool*, *what to remember*, *when to stop*,
and *how to coordinate with other agents*. RAG and tool-calling appear here only as capabilities
the agent *orchestrates* — the research focus is the control loop, not the retrieval.

Where the Gen AI catalogue expands **Retrieval Internals**, this one expands **Agent-Loop
Internals** in its place. **Guardrails Internals** appears in both, but here the focus shifts to
agent-specific hazards: runaway loops, unsafe tool actions, prompt injection via tool output,
memory poisoning, and multi-agent collusion/deadlock.

---

## How to read this catalogue

Every row has:

- **#** — project number / folder prefix in this document.
- **Project** — name + slug (folder name).
- **Category** — primary agentic-pattern bucket.
- **Core idea** — the problem it solves and the agentic mechanism it researches.
- **Guardrails focus** — which safety mechanisms this project is a good vehicle to study in depth.
- **Agent-loop focus** — the control-flow / planning / memory / tool pattern this project exercises.

The per-project deep doc expands each of these into full sections.

---

## Category legend

| Code | Category | Count |
|------|----------|-------|
| **CORE** | Agent Fundamentals — ReAct, tool loops, function calling, control flow | 7 |
| **PLAN** | Planning & Reasoning — decomposition, ToT, reflection, self-correction | 6 |
| **MEM** | Memory & State — episodic, semantic, procedural, working memory | 6 |
| **TOOL** | Tool & Environment Use — browser, code exec, computer use, API orchestration | 7 |
| **MA** | Multi-Agent Orchestration — supervisor, debate, swarm, hierarchical teams | 7 |
| **AUTO** | Autonomous & Long-Horizon — self-directed, open-ended, background agents | 5 |
| **SAFE** | Safety, Guardrails & HITL — approval gates, sandboxing, audit, injection defense | 5 |
| **EVAL** | Agent Evaluation & Benchmarking — trajectory eval, task success, agent-as-judge | 4 |
| **PROD** | Production & Observability — tracing, cost/latency, checkpointing, recovery | 3 |
| | **Total** | **50** |

---

## The 50 Projects

### Agent Fundamentals (7) — `Agent Fundamentals/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 01 | ReAct Agent from Scratch (`react-from-scratch`) | CORE | Build the reason→act→observe loop by hand (no framework) to expose every mechanic. | Step/iteration cap, malformed-action parsing guard, observation truncation. | Raw ReAct loop: thought/action/observation parsing, scratchpad assembly, stop condition. |
| 02 | Function-Calling Agent (`function-calling-agent`) | CORE | Native tool-calling loop using the model's structured tool API instead of text parsing. | Argument schema validation, tool allowlist, parallel-call limit. | Tool-call → execute → tool-result message loop; multi-tool and parallel calls. |
| 03 | Tool-Use Router Agent (`tool-router-agent`) | CORE | Agent selects the right tool from a large toolbox via description matching. | Tool-selection confidence gate, wrong-tool fallback, disabled-tool filter. | Tool selection policy; tool-spec retrieval when toolset is large; dispatch. |
| 04 | Conversational Agent with Tools (`conversational-tool-agent`) | CORE | Multi-turn chat that interleaves answers and tool calls while tracking dialogue state. | History truncation, tool-vs-chat intent guard, context-window budget. | Turn loop + tool loop interleaving; when to act vs when to answer. |
| 05 | Finite-State-Machine Agent (`fsm-agent`) | CORE | Model the agent as explicit states + transitions (LangGraph-style) for determinism. | State-validation guard, illegal-transition block, checkpoint on each node. | Graph nodes/edges, conditional routing, state reducer, checkpointing. |
| 06 | Streaming Agent with Interrupts (`streaming-interrupt-agent`) | CORE | Stream thoughts/actions token-by-token and allow mid-run cancellation/steering. | Mid-stream kill switch, partial-action discard, cost cap during stream. | Streaming event loop; interrupt/resume; partial-state handling. |
| 07 | Error-Recovery Agent (`error-recovery-agent`) | CORE | Agent that detects failed tool calls and retries, repairs args, or picks an alternative. | Retry budget, exponential backoff guard, poison-action detection. | Observe-error → diagnose → repair/retry/replace sub-loop; failure taxonomy. |

### Planning & Reasoning (6) — `Planning and Reasoning/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 08 | Plan-and-Execute Agent (`plan-and-execute`) | PLAN | Generate a full plan up front, execute steps, replan on deviation. | Plan-validation guard, step budget, destructive-step confirmation. | Planner → executor → replanner loop; plan representation; replan trigger. |
| 09 | Tree-of-Thoughts Agent (`tree-of-thoughts`) | PLAN | Explore multiple reasoning branches, score them, prune, and backtrack. | Branch-explosion cap, scorer-bias guard, depth/breadth limit. | ToT search: expand → evaluate → select/backtrack; search budget. |
| 10 | Reflexion / Self-Reflection Agent (`reflexion-agent`) | PLAN | Agent critiques its own failed attempts and stores lessons for the next try. | Reflection-loop cap, overcorrection guard, lesson-store PII check. | Attempt → self-critique → reflection memory → retry; verbal RL loop. |
| 11 | Self-Correction Code Agent (`self-correction-code`) | PLAN | Write code, run it, read errors/tests, and fix iteratively until green. | Sandbox execution, infinite-fix-loop cap, test-tampering guard. | Generate → execute → observe test output → repair loop; convergence check. |
| 12 | Hierarchical Task Decomposer (`task-decomposer`) | PLAN | Break a complex goal into a tree of sub-tasks and solve bottom-up. | Decomposition-depth guard, sub-task scope creep, dependency cycle detection. | Recursive decomposition; sub-task dependency graph; result aggregation. |
| 13 | Goal-Conditioned Planning Agent (`goal-conditioned-planner`) | PLAN | Maintain an explicit goal + success criteria and plan toward measurable completion. | Goal-drift detection, premature-completion guard, success-criteria validation. | Goal state tracking; progress estimation; plan-to-goal distance; stop gate. |

### Memory & State (6) — `Memory and State/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 14 | Episodic-Memory Agent (`episodic-memory-agent`) | MEM | Store and recall specific past events/interactions across sessions. | Memory write-validation, stale-episode decay, PII in episodes. | Episode encode → store → recency/relevance recall → inject into context. |
| 15 | Semantic-Memory Agent (`semantic-memory-agent`) | MEM | Distill interactions into durable facts/knowledge the agent reuses. | Fact-conflict resolution, false-memory guard, contradiction detection. | Fact extraction → consolidation → semantic recall; memory update policy. |
| 16 | Procedural-Memory Agent (`procedural-memory-agent`) | MEM | Learn reusable skills/procedures from successful runs and replay them. | Skill-validation before reuse, unsafe-procedure guard, versioning. | Trajectory → skill extraction → skill library → skill retrieval & replay. |
| 17 | Working-Memory & Context Manager (`working-memory-manager`) | MEM | Manage the limited context window: summarize, evict, page in/out. | Over-summarization guard, eviction of load-bearing facts, token budget. | Context assembly policy; summarize/compress/evict loop; scratchpad. |
| 18 | Memory-Consolidation Agent (`memory-consolidation`) | MEM | Background "sleep" process that merges, summarizes, and prunes memories. | Consolidation data-loss guard, merge-conflict handling, decay policy. | Offline consolidation loop; short→long-term transfer; forgetting curve. |
| 19 | Shared-Memory Multi-Session Agent (`shared-memory-agent`) | MEM | Multiple agents/sessions read-write a shared memory store safely. | Concurrent-write guard, read-after-write consistency, access scoping. | Shared store schema; locking/versioning; per-agent memory views. |

### Tool & Environment Use (7) — `Tool and Environment Use/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 20 | Web-Browsing Agent (`web-browsing-agent`) | TOOL | Navigate real web pages: click, read, fill forms, extract data. | Domain allowlist, injection-via-page-content guard, action confirmation. | Perceive (DOM/screenshot) → decide → act → observe loop; nav state. |
| 21 | Code-Interpreter Agent (`code-interpreter-agent`) | TOOL | Write and execute code in a sandbox to solve data/compute tasks. | Sandboxed exec, resource/time limits, filesystem/network isolation. | Generate code → run in sandbox → read stdout/err → iterate. |
| 22 | Computer-Use / GUI Agent (`computer-use-agent`) | TOOL | Control a desktop/GUI via screenshots + mouse/keyboard actions. | Action-confirmation gate, screen-region allowlist, undo/rollback. | Screenshot → ground elements → plan action → execute → re-observe. |
| 23 | API-Orchestration Agent (`api-orchestration-agent`) | TOOL | Chain multiple real REST/GraphQL APIs to fulfill a request. | Credential scoping, rate-limit guard, idempotency keys, PII in payloads. | Spec parse → call sequencing → response threading → error handling. |
| 24 | Database-Operations Agent (`database-ops-agent`) | TOOL | Safely query and mutate a database from natural language. | Read-only default, write-confirmation, SQL-injection & row-limit guard. | NL → plan → (read) query / (write) confirm → execute → verify loop. |
| 25 | File-System & Document Agent (`filesystem-agent`) | TOOL | Read, organize, transform, and write files/documents on disk. | Path allowlist, overwrite confirmation, destructive-op guard, backup. | Scan → plan file ops → dry-run → confirm → apply loop. |
| 26 | MCP Tool-Server Agent (`mcp-tool-agent`) | TOOL | Consume tools exposed over the Model Context Protocol dynamically. | Server-trust validation, tool-description injection guard, scope limits. | Discover tools → bind → call → handle results; dynamic tool registry. |

### Multi-Agent Orchestration (7) — `Multi-Agent Orchestration/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 27 | Supervisor-Worker System (`supervisor-worker`) | MA | A supervisor decomposes work and routes to specialist worker agents. | Role-scope enforcement, inter-agent message validation, routing-loop guard. | Supervisor routing loop; worker handoff; result aggregation. |
| 28 | Debate / Critic System (`debate-critic-system`) | MA | Two+ agents argue opposing positions; a judge or convergence decides. | Convergence/round cap, critic-grounding guard, collusion detection. | Propose → critique → revise rounds; judge/vote; convergence check. |
| 29 | Hierarchical Agent Teams (`hierarchical-teams`) | MA | Teams with sub-supervisors — nested orchestration for large tasks. | Delegation-scope guard, deadlock/loop detection across levels. | Nested graphs; team-local state; cross-team handoff protocol. |
| 30 | Swarm / Handoff Agents (`swarm-handoff`) | MA | Peer agents pass control to each other via explicit handoffs (no central boss). | Handoff-loop guard, context-leak-on-handoff, ownership tracking. | Decentralized handoff loop; shared conversation state; routing by capability. |
| 31 | Blackboard Collaboration System (`blackboard-system`) | MA | Agents read/write a shared blackboard; opportunistic contribution. | Write-conflict guard, stale-read detection, contribution validation. | Blackboard state; trigger conditions; contributor selection loop. |
| 32 | Role-Playing Crew (`role-playing-crew`) | MA | Fixed-role pipeline (e.g., researcher→analyst→writer→reviewer). | Per-role output validation, pipeline-stall guard, handback on failure. | Sequential role pipeline; artifact passing; review/rework loop. |
| 33 | Negotiation / Market Agents (`negotiation-agents`) | MA | Self-interested agents negotiate/bid to reach an allocation or deal. | Fairness/manipulation guard, deadlock timeout, bid-validation. | Offer/counter-offer loop; utility functions; settlement condition. |

### Autonomous & Long-Horizon (5) — `Autonomous and Long-Horizon/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 34 | Autonomous Task Agent (BabyAGI-style) (`autonomous-task-agent`) | AUTO | Self-generates, prioritizes, and executes a task queue toward an objective. | Task-explosion cap, objective-drift guard, spend/time budget. | Task-creation → prioritization → execution → result-feedback loop. |
| 35 | Background / Daemon Agent (`background-daemon-agent`) | AUTO | Long-running agent that wakes on triggers/schedule and acts unattended. | Unattended-action guard, dead-man's-switch, rate/spend caps. | Event/cron trigger → perceive → act → sleep; durable state across wakes. |
| 36 | Research & Report Agent (`deep-research-agent`) | AUTO | Multi-hour open-ended research producing a cited long-form report. | Source-trust scoring, scope/time budget, citation enforcement. | Iterative search→read→synthesize→gap-fill loop; outline-driven. |
| 37 | Goal-Pursuing Monitor Agent (`monitor-and-act-agent`) | AUTO | Watches a system/metric/feed and takes corrective action on conditions. | Action-threshold guard, false-positive damping, escalation policy. | Observe→evaluate-condition→act/alert loop; hysteresis; state memory. |
| 38 | Self-Improving Agent (`self-improving-agent`) | AUTO | Agent edits its own prompts/tools/skills based on performance feedback. | Self-modification sandbox, regression gate, rollback on degradation. | Run→evaluate→propose-change→A/B→adopt/revert loop; change log. |

### Safety, Guardrails & HITL (5) — `Safety Guardrails and HITL/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 39 | Human-in-the-Loop Approval Agent (`hitl-approval-agent`) | SAFE | Agent pauses for human approval before risky/irreversible actions. | Action risk-classification, approval gate, timeout policy, audit log. | Act→classify→(if risky) interrupt→await human→resume loop. |
| 40 | Sandboxed Execution Agent (`sandboxed-execution`) | SAFE | Run all agent actions inside strict capability/resource sandboxes. | Capability allowlist, resource quotas, network egress control, isolation. | Action→policy-check→sandbox-exec→result; capability broker. |
| 41 | Prompt-Injection Defense Agent (`injection-defense-agent`) | SAFE | Harden an agent against injection delivered via tool output / web / docs. | Tool-output quarantine, instruction/data separation, taint tracking. | Untrusted-content isolation loop; dual-LLM / spotlighting pattern. |
| 42 | Policy & Constitution Agent (`policy-guard-agent`) | SAFE | Enforce a written policy/constitution over every action and output. | Policy-match check, refusal path, override logging, escalation. | Pre-action + post-output policy evaluation loop; policy as judge. |
| 43 | Audit-Trail & Explainability Agent (`audit-trail-agent`) | SAFE | Record and justify every decision for traceability and review. | Tamper-evident log, decision-rationale capture, replay integrity. | Decision→log(state,action,rationale)→replayable trace; no silent steps. |

### Agent Evaluation & Benchmarking (4) — `Agent Evaluation/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 44 | Trajectory Evaluation Harness (`trajectory-eval-harness`) | EVAL | Score the full action trajectory, not just the final answer. | Judge-bias mitigation, reward-hacking detection, ground-truth leakage. | Trace capture → step-level + outcome scoring; trajectory diffing. |
| 45 | Task-Success Benchmark Runner (`task-success-benchmark`) | EVAL | Run agents against task suites (tool-use, web, coding) and measure pass rate. | Flaky-task detection, environment-reset integrity, time/step caps. | Env provisioning → run → success-check → aggregate; isolation per task. |
| 46 | Agent-as-Judge Framework (`agent-as-judge`) | EVAL | An agent evaluates another agent's reasoning + actions with a rubric. | Position/verbosity/self-preference bias guards, rubric grounding. | Rubric-driven evaluation loop over traces; pairwise + pointwise. |
| 47 | Cost / Latency / Reliability Profiler (`agent-profiler`) | EVAL | Measure tokens, tool latency, step count, and failure modes per run. | Threshold/alert guard, outlier detection, cost-regression gate. | Instrumented run → per-step metrics → aggregate profile; regression compare. |

### Production & Observability (3) — `Production and Observability/`

| # | Project (slug) | Category | Core idea | Guardrails focus | Agent-loop focus |
|---|----------------|----------|-----------|------------------|------------------|
| 48 | Observability & Tracing Layer (`agent-observability`) | PROD | Full tracing of every agent step (LangSmith/LangFuse/OTel-style). | PII redaction in traces, trace-sampling policy, retention limits. | Span-per-step tracing; thought/action/observation capture; dashboards. |
| 49 | Checkpointing & Recovery System (`checkpoint-recovery`) | PROD | Durably persist agent state so runs survive crashes and can resume. | State-corruption guard, idempotent resume, partial-side-effect handling. | Checkpoint-on-node → crash → resume-from-last; time-travel/rewind. |
| 50 | Scalable Agent Runtime (`scalable-agent-runtime`) | PROD | Serve many concurrent agent sessions with queuing, isolation, backpressure. | Per-session isolation, resource quotas, runaway-session kill, fairness. | Session lifecycle; concurrency control; durable queue; graceful shutdown. |

---

## Per-Project Deep-Doc Template (applied to every folder)

Each `<Category>/<Project Name>/README.md` will contain these sections:

1. **Project Overview** — purpose, problem, objectives, use cases.
2. **Functional & Non-Functional Requirements** — tables.
3. **System Architecture & Design** — Mermaid architecture + data-flow diagrams.
4. **Module-by-Module Breakdown** — each component, responsibility, inputs/outputs.
5. **Technology Stack** — frameworks (LangGraph/LangChain/CrewAI/AutoGen/etc.), models, stores, services.
6. **State & Data Schema** — agent-state object + any DB/ER + memory/checkpoint tables.
7. **Tool / API Documentation** — tool contracts (name, args schema, returns, errors) + any service endpoints.
8. **Agent-Loop Internals** ← *expanded (replaces Retrieval Internals)*
   - Control flow: the exact loop/graph (nodes, edges, conditions, stop criteria).
   - State shape: the concrete agent-state object passed between steps.
   - Planning/memory/tool mechanics specific to this project.
   - **Shape of one step** (concrete thought/action/observation or state transition example).
   - Budgets & tuning (max steps, temperature, timeouts, branch/round limits) + notes.
9. **Guardrails Internals** ← *expanded*
   - Input guardrails (validation, prompt-injection defense, PII, scope/topic filter).
   - Action guardrails (tool allowlist, argument validation, risk classification, confirmation).
   - Output guardrails (schema validation, grounding/faithfulness, toxicity, PII redaction).
   - Loop guardrails (step/iteration caps, cost/time budgets, deadlock/oscillation detection).
   - Failure handling (refusal, repair loop, fallback, rollback) + where each guardrail sits (diagram).
10. **Workflow (End-to-End Sequence)** — Mermaid sequence diagram.
11. **Installation & Configuration** — env vars, dependencies, setup steps (described).
12. **Execution & Deployment** — run + deploy procedures.
13. **Testing Strategy & Test Cases** — unit/integration/trajectory-eval + concrete case table.
14. **Results, Limitations, Improvements**.
15. **Conclusion & References**.

---

## Build Order (proposed batches)

I'll write deep docs in batches of ~5–7, each a reviewable checkpoint:

- **Batch 1 (Agent Fundamentals):** 01–07 — establishes the agent-loop vocabulary reused everywhere.
- **Batch 2 (Planning & Reasoning):** 08–13.
- **Batch 3 (Memory & State):** 14–19.
- **Batch 4 (Tool & Environment Use):** 20–26.
- **Batch 5 (Multi-Agent Orchestration):** 27–33.
- **Batch 6 (Autonomous & Long-Horizon):** 34–38.
- **Batch 7 (Safety, Guardrails & HITL):** 39–43.
- **Batch 8 (Evaluation):** 44–47.
- **Batch 9 (Production & Observability):** 48–50.

Each batch = one folder-per-project with a full `README.md`.

---

## Status tracker

| # | Project | Status |
|---|---------|--------|
| 01 | ReAct Agent from Scratch | ☑ |
| 02 | Function-Calling Agent | ☑ |
| 03 | Tool-Use Router Agent | ☑ |
| 04 | Conversational Agent with Tools | ☑ |
| 05 | Finite-State-Machine Agent | ☑ |
| 06 | Streaming Agent with Interrupts | ☑ |
| 07 | Error-Recovery Agent | ☑ |
| 08 | Plan-and-Execute Agent | ☑ |
| 09 | Tree-of-Thoughts Agent | ☑ |
| 10 | Reflexion / Self-Reflection Agent | ☑ |
| 11 | Self-Correction Code Agent | ☑ |
| 12 | Hierarchical Task Decomposer | ☑ |
| 13 | Goal-Conditioned Planning Agent | ☑ |
| 14 | Episodic-Memory Agent | ☑ |
| 15 | Semantic-Memory Agent | ☑ |
| 16 | Procedural-Memory Agent | ☑ |
| 17 | Working-Memory & Context Manager | ☑ |
| 18 | Memory-Consolidation Agent | ☑ |
| 19 | Shared-Memory Multi-Session Agent | ☑ |
| 20 | Web-Browsing Agent | ☑ |
| 21 | Code-Interpreter Agent | ☑ |
| 22 | Computer-Use / GUI Agent | ☑ |
| 23 | API-Orchestration Agent | ☑ |
| 24 | Database-Operations Agent | ☑ |
| 25 | File-System & Document Agent | ☑ |
| 26 | MCP Tool-Server Agent | ☑ |
| 27 | Supervisor-Worker System | ☑ |
| 28 | Debate / Critic System | ☑ |
| 29 | Hierarchical Agent Teams | ☑ |
| 30 | Swarm / Handoff Agents | ☑ |
| 31 | Blackboard Collaboration System | ☑ |
| 32 | Role-Playing Crew | ☑ |
| 33 | Negotiation / Market Agents | ☑ |
| 34 | Autonomous Task Agent (BabyAGI-style) | ☑ |
| 35 | Background / Daemon Agent | ☑ |
| 36 | Research & Report Agent | ☑ |
| 37 | Goal-Pursuing Monitor Agent | ☑ |
| 38 | Self-Improving Agent | ☑ |
| 39 | Human-in-the-Loop Approval Agent | ☑ |
| 40 | Sandboxed Execution Agent | ☑ |
| 41 | Prompt-Injection Defense Agent | ☑ |
| 42 | Policy & Constitution Agent | ☑ |
| 43 | Audit-Trail & Explainability Agent | ☑ |
| 44 | Trajectory Evaluation Harness | ☑ |
| 45 | Task-Success Benchmark Runner | ☑ |
| 46 | Agent-as-Judge Framework | ☑ |
| 47 | Cost / Latency / Reliability Profiler | ☑ |
| 48 | Observability & Tracing Layer | ☑ |
| 49 | Checkpointing & Recovery System | ☑ |
| 50 | Scalable Agent Runtime | ☑ |
