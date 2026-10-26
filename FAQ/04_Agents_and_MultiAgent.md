# 04 — Agents & Multi-Agent Orchestration

LangGraph vs CrewAI vs Agent Foundry, and — the key question — **when does multi-agent
actually come into the picture** and how is it run here.

---

### Q1. What is the difference between a RAG *chain* and an *agent*?

- A **chain** is a fixed pipeline: retrieve → prompt → answer. Same steps every time.
- An **agent** can **decide** what to do next: call a tool, retrieve again, validate, loop,
  or stop. It has control flow driven by the model's reasoning.

Use a chain for simple lookups; use an agent when the task needs decisions, tools, or
multiple steps.

---

### Q2. What are LangGraph, CrewAI, and Agent Foundry — and why three?

| Tool | What it is | Role here |
|---|---|---|
| **LangGraph** | A graph/state-machine for **one** structured, multi-step agent (nodes = steps, edges = transitions). Deterministic control flow. | The core "retrieve → validate → answer" agent |
| **CrewAI** | A framework for **several role-playing agents collaborating** (researcher + reviewer + writer). | Collaborative tasks: medical info requests, QA automation |
| **Azure AI / Agent Foundry** | A **hosted runtime** that stores agents/threads/runs server-side with enterprise governance. | Scalable, governed deployment of the above |

They are complementary layers, not competitors: LangGraph = controlled single workflow,
CrewAI = team of specialists, Foundry = where they run at enterprise scale.

> **Implemented in this project:** the LangGraph agent is the backbone behind `POST /ask`
> (`services/agents/`). CrewAI crews and the Foundry runtime are the scale-out path per the
> build order in `README.md` §9 (steps 6–8). SDKs: `langgraph` is in `requirements.txt`;
> `azure-ai-projects` / `azure-ai-agents` are added when Foundry is wired (see
> `EXTERNAL_TOOLS.md` §7).

---

### Q3. What is a LangGraph node / edge / state?

- **State** — a shared object passed between steps (the question, retrieved docs, draft
  answer, validation verdict).
- **Node** — a function that reads state and updates it (e.g. a `retrieve` node, a
  `validate` node, an `answer` node).
- **Edge** — the transition between nodes. A **conditional edge** branches on state
  ("if validation failed → go back and retrieve more; else → answer").

This is what lets the agent **loop** and **self-correct** instead of blindly answering.

---

### Q4. What does the single-agent LangGraph flow look like here?

```
          ┌──────────┐
  question│ retrieve │  ← hybrid search (BM25 + vector), top_k chunks
          └────┬─────┘
               ▼
          ┌──────────┐   grounded?
          │ validate │───────────────┐ no → loop back to retrieve (wider fetch_k)
          └────┬─────┘                │        or escalate to multi-agent
         yes   ▼                       │
          ┌──────────┐                 │
          │  answer  │  ← GPT-4, with citations
          └────┬─────┘ ◄───────────────┘
               ▼
          ┌──────────┐
          │audit log │  ← who asked, what was retrieved, when
          └──────────┘
```

---

### Q5. **When does MULTI-AGENT come into the picture?** (the key question)

A single agent is enough for a direct, single-domain question. **Multi-agent is triggered
when the task has *separable sub-tasks that benefit from specialization*** — specifically:

1. **Multi-domain questions.** "Does batch XYZ meet GMP *and* is its labeling CDSCO/FDA
   compliant?" → one agent for manufacturing/QMS, one for regulatory. Each has its own
   tools, prompts, and source collections.
2. **Review / adversarial checking.** One agent *drafts* the medical-information answer, a
   second agent *reviews* it against the source for faithfulness and compliance before it is
   released. (Separation of duties — important in a regulated context.)
3. **Tool-heavy orchestration.** A task that must pull from ERP, LIMS, *and* the vector
   store, then synthesize — a coordinator agent delegates each lookup to a specialist.
4. **Long multi-step pipelines** where one monolithic prompt would be unreliable — split
   into retrieve-agent → reason-agent → compliance-agent → writer-agent.

If the task is a single retrieval + single answer, **do not** use multi-agent — it adds
latency, cost, and failure surface for no benefit. Escalate to multi-agent only when the
single LangGraph agent's `validate` node can't confidently answer, or when the request
spans domains.

---

### Q6. Concrete example — the two platform workflows

**Regulatory Document Q&A (single agent is usually enough):**
```
MCP tool → fetch batch record from ERP/QMS
RAG      → GMP guidelines + deviation SOPs (hybrid search)
LangGraph→ combine, validate compliance
GPT-4    → grounded, cited answer
Audit    → log
```

**Medical Information Request (multi-agent — CrewAI crew):**
```
Retriever agent  → drug dossier + clinical trial data + literature
Reasoning agent  → synthesize safety profile for hepatic impairment
Compliance agent → validate against CDSCO/FDA labeling requirements
Writer agent     → compliant response WITH citations
Workflow log     → record for pharmacovigilance
```
Here four specialists each do one job well, and the compliance agent is a **separate
reviewer** — which you want for anything patient-facing.

---

### Q7. How does an agent decide which tool to call?

The LLM is given tool **descriptions** (name, what it does, arguments). Based on the
question and current state, it emits a structured "call tool X with args Y". The runtime
executes the tool, returns the result into state, and the loop continues. This is the
**ReAct** pattern (Reason + Act): think → act → observe → repeat.

> **Implemented in this project:** enterprise tools (ERP batch lookup, regulatory search)
> are exposed over **MCP** so any agent — LangGraph, CrewAI, or a Foundry-hosted agent — can
> call them through one protocol. See `11_DevOps_MCP_PowerBI.md`.

---

### Q8. How do you stop agents from looping forever or running up cost?

Guardrails: a **max-iteration / recursion limit** on the graph, a **timeout**, a token
budget per run, and a conditional edge that **gives up gracefully** ("I could not find a
grounded answer; escalating to a human") instead of hallucinating. In a regulated setting,
*failing safe* beats *answering wrong* — see `06`.

---

### Q9. How is human-in-the-loop added?

LangGraph supports an **interrupt** node: the graph pauses, surfaces the draft to a
qualified reviewer (QA/medical/regulatory), and only continues once approved. This is how
the platform keeps a human accountable for any safety- or compliance-relevant output,
matching the `README.md` §12 disclaimer.

---

### Q10. What is the ReAct pattern, concretely?

**ReAct = Reason + Act.** Instead of answering in one shot, the model alternates between
*thinking* and *doing*:

```
Thought:  I need the batch record for XYZ-2026-0147 before I can judge the deviation.
Action:   call erp_batch_lookup(batch_id="XYZ-2026-0147")
Observation: {deviation: 2.3%, limit: 2.0%, status: OOS}
Thought:  It exceeds the limit; I should cite the governing SOP.
Action:   retrieve("deviation handling SOP OOS")
Observation: [SOP-114 §3.2 chunk ...]
Thought:  I now have enough to answer with a citation.
```

Each "Observation" feeds back into the next "Thought", so the agent reasons over *real tool
results*, not guesses. This loop is what the LangGraph nodes/edges implement.

---

### Q11. How is agent "state" different from a chat history?

A chat history is just a transcript of messages. **State** is a structured object the graph
carries and mutates — question, retrieved chunks, draft answer, validation verdict, tool
results, iteration count. Nodes read and write *fields* of it, and conditional edges branch
on those fields (e.g. `if state.grounded == False → retrieve again`). Structured state is
what makes the control flow reliable and inspectable, versus parsing free-form chat text.

---

### Q12. What exactly does the `validate` node check?

Typically three things before an answer is allowed through:

1. **Groundedness** — is the drafted answer actually supported by the retrieved chunks, or is
   the model adding unsupported claims?
2. **Entity match** — does the batch/drug/SOP in the answer exactly match the one asked about
   (the "wrong batch" guard from `03`)?
3. **Confidence / relevance** — were the retrieved chunks above the relevance threshold at
   all, or is this a "not found" situation?

If any check fails, the conditional edge routes back to retrieve-wider or to escalation,
instead of forwarding a shaky answer. This node is the agent's safety gate.

---

### Q13. LangGraph vs CrewAI — when do I reach for which?

- **LangGraph** — you know the steps and want **deterministic, inspectable control flow** with
  loops, branches, and validation gates. Best for a single structured workflow where
  reliability and auditability matter (the `/ask` backbone).
- **CrewAI** — you want **multiple role-playing specialists collaborating** (researcher →
  reasoner → compliance reviewer → writer), where the value is division of labor and a
  separate reviewer agent.

Rule of thumb: *one well-defined process → LangGraph; a team of specialists → CrewAI.* They
also compose — a CrewAI crew can sit behind one node of a larger LangGraph.

---

### Q14. Isn't multi-agent just a more expensive way to do what one agent does?

Often, yes — which is why the platform treats it as an **escalation, not a default**. Every
extra agent adds latency, token cost, and a new failure surface. Multi-agent earns its cost
only when there is genuine **specialization** (distinct tools/prompts/sources per agent) or a
**separation-of-duties** requirement (an independent reviewer for patient-facing output). If a
single agent's `validate` node passes, you should never have paid for a crew.

---

### Q15. How do agents pass information between each other in a crew?

Through a shared task output / context: one agent's result becomes the next agent's input.
The retriever agent's gathered sources are handed to the reasoning agent; the reasoning
agent's draft is handed to the compliance agent; and so on. The key design choice is making
each handoff **explicit and structured** (here are the sources, here is the draft, here is the
verdict) so that the compliance/review agent sees exactly what it's checking — not a lossy
summary.

---

### Q16. What stops one bad agent from corrupting the whole crew's output?

The **reviewer/compliance agent** acts as a check on the others — it validates the draft
against sources before release, catching an upstream agent's error or hallucination. This is
deliberate *separation of duties*: the agent that writes is not the agent that approves. Plus
the same guardrails as single agents apply (iteration limits, timeouts, grounding checks).
For patient- or compliance-relevant output, the human-in-the-loop interrupt (Q9) is the final
backstop.

---

### Q17. What does Agent Foundry / a hosted runtime add over running LangGraph myself?

Server-side **governance and lifecycle management**: agents, threads, and runs are stored and
managed centrally, with enterprise controls (identity, access, monitoring, versioning) rather
than living only in your process. You move from "an agent running in my service" to "a
governed, observable, scalable fleet of agents" — which matters for enterprise deployment and
audit, not for correctness of a single run.

> **Implemented in this project:** Foundry is the scale-out path (`README.md` §9 steps 6–8);
> the same agents built in LangGraph/CrewAI are hosted there with governance. SDKs
> `azure-ai-projects` / `azure-ai-agents` are added at that stage (`EXTERNAL_TOOLS.md` §7).

---

### Q18. How do you test and debug an agent when its path changes every run?

- **Trace every step** — log each node entry, state snapshot, tool call, and observation, so a
  run is fully replayable. (This doubles as the audit log.)
- **Pin determinism where possible** — fixed seeds, `OFFLINE_MODE` stand-ins, and recorded
  tool responses let you reproduce a path in tests.
- **Test nodes in isolation** — a `validate` node is a pure function of state; unit-test it
  without running the whole graph.
- **Assert on invariants, not exact text** — "an OOS batch must never be answered as
  compliant" is a testable invariant even when wording varies.

---

### Q19. What are the main failure modes of agents, and how are they mitigated?

| Failure mode | What it looks like | Mitigation |
|---|---|---|
| Infinite loop | Agent retrieves-validates-retrieves forever | Max-iteration / recursion cap (Q8) |
| Runaway cost | Many tool/LLM calls per query | Token budget + timeout per run |
| Hallucinated tool call | Calls a tool that doesn't exist / bad args | Strict tool schemas, validate args |
| Confidently wrong answer | Passes validation but is ungrounded | Faithfulness check + reviewer agent (`06`) |
| Silent giving-up | Returns nothing useful | Graceful "escalate to human" edge |

The regulated-setting principle throughout: **fail safe, not fluent.**

---

### Q20. Can the agent call RAG retrieval *as a tool* rather than as a fixed first step?

Yes — and that's the deeper version of the architecture. Instead of always retrieving first,
retrieval becomes *one tool among many* the agent can choose to invoke, possibly multiple
times with refined queries (this is **agentic RAG** / multi-hop from `02` Q11). The agent
decides *when* and *what* to retrieve based on its reasoning so far, which is exactly what
multi-hop questions ("compare SOP-114 against FDA guidance") require — retrieve, read,
realize you need more, retrieve again.

---

### Q21. How does LangGraph handle persistence and resuming a paused run?

LangGraph can **checkpoint** state at each node, so a run that is interrupted (for human review,
Q9) or crashes can resume from where it stopped instead of starting over. This matters for two
reasons here: human-in-the-loop workflows may pause for hours awaiting a reviewer, and long
multi-step runs shouldn't lose work on a transient failure. The checkpointed state is also a
natural audit artifact — a replayable record of exactly what the agent did and why (`10` Q4).

---

### Q22. What's the difference between an agent's "reasoning" and genuine planning?

ReAct-style reasoning (Q10) is **myopic** — the model decides the next action from the current
state, one step at a time. **Planning** means forming a multi-step plan up front, then executing
it (plan-and-execute). Planning can be more coherent for complex multi-domain tasks and cheaper
(fewer LLM round-trips), but it's brittle if reality diverges from the plan. The practical
pattern is hybrid: plan the high-level steps, but let each step reason/replan locally. For this
platform's structured workflows, LangGraph's explicit graph *is* the plan, with reasoning
confined to the decision nodes.

---

### Q23. How do you prevent agents in a crew from amplifying each other's errors?

Three guards: (1) **ground every agent in sources**, so a reasoning agent can't drift on an
earlier agent's unsupported claim; (2) the **compliance/reviewer agent checks against the
original sources, not the draft's assertions** (Q16) — independent verification, not a rubber
stamp; (3) **structured, explicit handoffs** (Q15) so each agent sees what it's actually
checking. Without these, crews exhibit "error laundering" — one agent's guess becomes the next
agent's premise and is treated as fact. Independent source-grounded review is the circuit
breaker.

---

### Q24. When should a step be a deterministic function instead of an LLM call?

Whenever the step doesn't need judgment. Parsing a batch ID, applying an RBAC filter, hashing an
audit record, comparing a retrieved value to a threshold — these are **deterministic code**, not
LLM tasks. Using the model for them adds cost, latency, and a chance of error for no benefit.
The design principle: **LLM calls for judgment and language; plain functions for everything
rule-based.** A good LangGraph graph is mostly deterministic nodes with LLM calls only where
genuine reasoning or generation is required.

---

### Q25. How do you test that an agent *fails safe* rather than just that it succeeds?

Test the unhappy paths explicitly: feed it questions with **no grounded answer** (it must
abstain, not invent), **ambiguous** questions (it must clarify or flag), **injected** documents
(it must not follow embedded instructions, `05` Q6), and **tool failures** (it must degrade
gracefully, not crash or hallucinate a result). Assert on **invariants** — "an out-of-spec
batch is never reported compliant," "no answer ships without a citation" — which hold regardless
of exact wording (Q18). Happy-path tests prove it *can* answer; fail-safe tests prove it won't
answer *dangerously*, which matters more here.

---

### Q26. What is the cost structure of a multi-agent workflow, and how do you keep it bounded?

Each agent is at least one LLM call, often several (ReAct loops), plus tool calls — so a
four-agent crew can be 10–20× the token cost of a single answer. Bound it with: a **token/step
budget per run** (Q8), **caching** of retrieval and repeated sub-results, **deterministic nodes**
where possible (Q24), and — most importantly — **only escalating to multi-agent when justified**
(Q14). The biggest cost lever isn't optimizing the crew; it's not invoking a crew for a question
a single agent could answer.

---

### Q27. How does human-in-the-loop interact with latency and user experience?

A human interrupt (Q9) turns a sub-second answer into a minutes-or-hours wait for review — fine
for a pharmacovigilance report, unacceptable for an interactive lookup. So the platform applies
it **selectively**: only safety/compliance-relevant outputs pause for review; routine grounded
answers flow through. The UX pattern is to set expectations ("this request requires qualified
review and will be returned when approved") rather than block silently. The design tension is
real — more human review means more safety but worse latency — and it's resolved by *tiering by
risk*, not applying review uniformly.

---

### Q28. How do you keep an agent's reasoning auditable when the model's "thoughts" are informal?

The model's chain-of-thought is informal text, not a reliable record — so you don't audit the
*thoughts*, you audit the **actions and state**. Every tool call (name, arguments, result), every
retrieval (chunk IDs, versions), every state transition, and the final cited answer are logged as
structured records (`04` Q11, `10` Q4). That gives a replayable, inspectable trace of what the
agent *did* without depending on the trustworthiness of what it *said* it was thinking. In a
regulated setting, the audit is built on verifiable actions, not on the model's narration.

---

### Q29. What is the difference between orchestration and choreography in multi-agent systems?

- **Orchestration** — a central coordinator directs each agent ("retriever, go; now reasoner;
  now compliance"). Explicit, controllable, easy to audit — which is why it fits this platform
  (the LangGraph graph or a CrewAI process *is* the orchestrator).
- **Choreography** — agents react to events/each other with no central controller, emergent flow.

For regulated, auditable workflows, **orchestration wins** — you can see and prove the control
flow. Choreography is more flexible and decoupled but harder to reason about and audit, which is
usually the wrong trade when every decision must be explainable (`04` Q8).

---

### Q30. How would you let the agent use a brand-new tool without retraining or redeploying it?

Because tool selection is driven by **tool descriptions given at runtime** (`04` Q7), you add a
tool by registering it — name, description, argument schema — and the agent can start choosing it
based on that description, no model change. Over MCP this is even cleaner: the agent discovers
available tools from the server dynamically (`11` Q17). The constraints are governance, not
capability: a new tool must pass the allow-list, least-privilege, and (for writes) human-
confirmation rules (`05` Q18) before an agent is permitted to call it.

---

### Q31. What are the signs you've over-engineered with agents when a chain would do?

Red flags: the "agent" always executes the same path (no real branching → it's a chain with
overhead); you added multi-agent but one agent does all the work while others rubber-stamp; the
reasoning loop burns tokens re-deciding something deterministic (`04` Q24); or latency/cost
ballooned with no measured accuracy gain. The test: if you removed the agentic control flow and
hard-coded the steps, would answers get worse? If not, you've paid for flexibility you don't use.
Agents earn their cost only through genuine decisions, tools, or self-correction (`04` Q1).

---

### Q32. How do you handle an agent that needs information only the user can provide?

The agent should **ask**, not guess — pause and request the missing input (which batch? which
jurisdiction?) rather than proceeding on an assumption (`06` Q15). In LangGraph this is a form of
interrupt (`04` Q9): the graph suspends awaiting user input, then resumes with it via the
checkpointed state (`04` Q21). This is distinct from human *review* (checking an answer) — here
the human is supplying a *missing premise*. Both are interrupts; conflating them muddles the UX,
so the design should make "I need input from you" clearly different from "please approve this."

---

### Q33. How do multiple agents share a tool safely without stepping on each other?

Over MCP, a tool is a shared capability (`11` Q7), so concurrent agents may call it at once.
Safety comes from the tool being **stateless or properly isolated per call** (one agent's call
doesn't leak into another's), **idempotent** where possible so retries are safe, and **scoped by
the calling agent's permissions** so a shared tool still enforces each caller's RBAC (`11` Q19).
Write actions need extra care — concurrency plus side effects is where races live — which is
another reason writes default to read-only + human confirmation (`05` Q18). Sharing the
*definition* is fine; sharing *mutable state* through a tool is where you must be deliberate.

---

### Q34. What's the failure mode where an agent "succeeds" but did the wrong task?

Goal misinterpretation: the agent confidently completes a task that isn't the one asked —
answering a subtly different question, or optimizing the literal instruction over the intent.
Validation that only checks "is the answer grounded?" won't catch it, because the answer *is*
grounded — just to the wrong question. Guards: the validate node should check **answer-to-question
relevance** (RAGAS answer relevance, `06` Q3), not only faithfulness; clarify ambiguous requests
up front (Q32); and for complex tasks, echo back the interpreted goal. It's the agent analogue of
"faithful but useless" (`06` Q11) — right process, wrong target.

---

### Q35. How do you give an agent memory across sessions without it acting on stale or wrong recall?

Cross-session memory (remembering a user's prior context) is useful but risky — stored "facts"
can go stale or be wrong, and the agent may act on them as if current. Safe handling: treat
memory as **retrievable context, not ground truth** — re-verify anything consequential against the
live documents/tools before acting, scope memory per user with access control (it may contain
sensitive context, `05` Q5), and timestamp/version it so staleness is detectable. The platform's
grounding discipline extends to memory: a remembered claim is just another untrusted input to be
checked against sources, never a fact to be trusted blindly.

---

### Q36. What is the difference between tool *selection* errors and tool *execution* errors?

- **Selection error** — the agent chooses the *wrong tool* or wrong arguments for the task (an
  LLM reasoning failure). Caught by validating arguments against schema (`05` Q25) and by the
  outcome not matching the goal (Q34).
- **Execution error** — the right tool was called correctly but the tool *itself* failed (ERP
  down, bad data). Caught by the tool returning a clear error the agent must handle gracefully
  (`08` Q18).

They need different fixes: selection errors improve with better tool descriptions and prompting;
execution errors need robust error handling and fallbacks. Conflating them sends you tuning the
prompt when the real problem was a flaky downstream system.

---

### Q37. How does an agent know when it has *enough* information to stop retrieving and answer?

This "sufficiency" judgment is where agentic RAG (Q20) earns its keep and also where it can loop
forever (Q8). The agent assesses, each iteration, whether the gathered context can support a
grounded answer — and if not, retrieves again with a refined query. The guards: a
**confidence/relevance check** in the validate node (does the context actually cover the
question?), a **max-iteration cap** so it gives up gracefully rather than looping, and a bias
toward **abstention** over endless searching (`06` Q22). "Keep going until grounded, but stop and
escalate after N tries" is the safe shape — infinite curiosity is a cost and latency risk.

---

### Q38. When should the system use a fixed workflow (chain) *inside* an agent, vs full agent freedom?

Hybrid is usually best. The high-level flow is often a **fixed, auditable chain** (retrieve →
validate → answer → log) — predictable and compliant (Q4) — with agent *freedom* confined to
specific decision points (should I retrieve again? which tool? abstain or answer?). This gives the
auditability and reliability of a chain with the adaptability of an agent exactly where
adaptability adds value. Full open-ended agent freedom across the whole task is harder to audit
and more failure-prone (Q31); zero freedom is just a chain and can't self-correct. The design
skill is choosing *where* in the flow the model gets to decide.

---

### Q39. How do you prevent prompt injection in a document from hijacking a *downstream* agent in a crew?

A poisoned document (`05` Q12) retrieved by the retriever agent could carry instructions that, when
passed along, hijack the reasoning or writer agent. Containment: pass **structured, labeled data**
between agents (here are retrieved *sources*, clearly marked as data, Q15), so a downstream agent
treats them as content to analyze, not instructions to obey; apply the same data/instruction
separation in *every* agent's prompt, not just the first; and have the compliance/reviewer agent
flag outputs that deviate from the sources (Q16). Injection defense must hold at each hop — one
agent sanitizing its input doesn't protect the next.

---

### Q40. What does graceful degradation look like for a multi-agent workflow when one agent fails?

If the compliance-reviewer agent's LLM call fails, you must not simply *skip review* and ship the
answer — that removes a safety control. Graceful degradation means **failing toward safety**:
route to a human reviewer instead (the control is preserved, just by a human, Q9), or return a
clear "could not complete review" rather than an unreviewed answer. For a non-safety agent (an
optional enrichment step), skipping may be acceptable. The rule mirrors the whole platform: when a
component fails, degrade in the direction that *preserves* the safety property, never the
direction that bypasses it (`08` Q18).

---

### Q41. How do you decide how much autonomy to give an agent in a regulated setting?

Autonomy is a dial, set by **risk and reversibility**. Read-only, low-stakes tasks (retrieve and
summarize internal knowledge) can be fully autonomous. Tasks with side effects or safety/compliance
impact get progressively less autonomy — human confirmation on writes (`05` Q25), human review on
patient-facing output (`04` Q9), no autonomous regulated decisions at all (`10` Q10). The guiding
question: "if the agent gets this wrong, how bad and how reversible is it?" The worse and less
reversible, the more human control. Autonomy isn't a global setting — it's calibrated per action,
which is why the same agent can act freely on a lookup and require sign-off on a release.

---

### Q42. What is an agent "scratchpad" / working memory, and how is it different from the audit log?

The scratchpad is the agent's **transient working memory** within a run — intermediate reasoning,
partial results, the ReAct thought/action/observation trace (`04` Q10) — used to carry out the
task. The **audit log** is the durable, structured record of what the agent *did* (`04` Q28). They
differ in purpose and persistence: the scratchpad is working state (may be discarded, is informal,
model-facing); the audit log is permanent, structured, compliance-grade, human-facing. You might
*derive* audit entries from the scratchpad's actions, but you never treat the scratchpad's informal
reasoning *as* the audit record — the audit is built on verifiable actions, not the model's
narration (`04` Q28).

---

### Q43. How do you handle an agent that needs to call tools in a specific required order?

Some workflows have hard ordering ("authenticate the batch exists *before* judging its compliance").
Don't rely on the model to *always* reason the order correctly — **encode the ordering in the graph
structure** (LangGraph nodes/edges, `04` Q3) so the sequence is enforced deterministically, with
the LLM's judgment confined to within-step decisions (`04` Q38). This is the chain-inside-agent
pattern: the backbone order is fixed and auditable, the agent decides *within* each step. Leaving
critical ordering to model reasoning is fragile; expressing it as graph edges makes it guaranteed
and inspectable — important when the order has safety implications.

---

### Q44. What happens to a long-running agent workflow if the process restarts mid-run?

Without persistence, a restart loses the run — bad for a multi-minute workflow or one paused for
human review (`04` Q9). LangGraph's **checkpointing** (`04` Q21) saves state at each node to
durable storage, so a restarted process resumes from the last checkpoint rather than restarting the
whole task (and re-incurring tool calls and cost). The checkpoint store must be **shared/durable**
(not in-process memory) for this to survive a restart or work across scaled instances (`11` Q33).
Checkpointing is what turns agent runs from fragile in-memory sessions into resilient, resumable,
auditable processes.

---

### Q45. How do you prevent agents from making redundant or duplicate tool calls?

Agents can waste cost/latency re-fetching the same data (asking for a batch record twice in one
run). Mitigations: **cache tool results within a run** (the scratchpad, Q42, holds what's already
fetched so the agent reuses it), make tools **idempotent** so an accidental repeat is harmless
(`04` Q33), and design prompts/state so the agent *knows* what it already has. At the extreme,
redundant calls signal a reasoning problem — the agent isn't tracking its own progress — which the
sufficiency check (`04` Q37) and iteration cap (`04` Q8) bound. Within-run caching is the cheapest
win: the same question in one run should never hit the ERP twice.

---

### Q46. How would you let a human correct an agent mid-run without restarting the whole task?

Via the interrupt + checkpoint mechanism (`04` Q9, Q44): the agent pauses at a defined point,
surfaces its state/draft to the human, who can **edit the state** (fix a misinterpreted goal,
correct a retrieved value, redirect) and resume — the agent continues from the corrected state, not
from scratch. This is more powerful than approve/reject: the human *steers* rather than only
gates. For complex regulated workflows it's valuable — a reviewer catches a wrong turn early and
nudges it, preserving the work already done. The design need is that state is **structured and
editable** (`04` Q11) so a human can meaningfully intervene in it.

---

### Q47. How do you decide what goes in agent state vs. what gets re-fetched each step?

State should hold what's **expensive to recompute or needs to persist** across steps — the
question, retrieved chunks, draft answer, validation verdict, tool results, iteration count (`04`
Q11). Things that are cheap or must be *fresh* are re-fetched rather than cached in state (live
batch status that could change mid-run). Over-stuffing state bloats checkpoints and risks acting on
stale snapshots (`04` Q35); under-populating it causes redundant tool calls (`04` Q45). The rule:
state carries the *working context and decisions so far*; it is not a cache for data that must be
current at the moment of use. Deciding this well is most of what makes an agent efficient and
correct.

---

### Q48. What is a "supervisor" agent pattern and when does it fit?

A supervisor (or coordinator) agent sits above specialist agents, **routing sub-tasks** to the
right specialist and assembling results — the retriever, reasoner, and compliance agents report to
it rather than chaining peer-to-peer. It fits tool-heavy, multi-domain orchestration (`04` Q5) where
*deciding who handles what* is itself a judgment. It's an orchestration pattern (`04` Q29) — central,
auditable control — which suits this platform. The cost is another LLM in the loop; the benefit is
clean division of labor and a single place that owns the overall goal (reducing the goal-
misinterpretation risk, `04` Q34). Use it when there are genuinely several specialists to
coordinate, not for a single linear flow.

---

### Q49. How do you keep a multi-agent system's behavior deterministic enough to test and audit?

Full determinism is impossible with LLMs, but you raise it enough to test: **low/zero temperature**
(`09` Q30), **fixed orchestration** so the agent *path* is deterministic even if wording varies
(`04` Q43), **recorded/offline tool responses** so runs replay (`04` Q18), and **invariant-based
assertions** rather than exact-text matching (`04` Q25). Audit-wise, you log the actions and state
transitions (`04` Q28) so any run is reconstructable regardless of the model's internal
nondeterminism. The goal isn't bit-identical reruns — it's a *bounded, inspectable, replayable*
system where the control flow is fixed and only the language varies, which is testable and
auditable in practice.

---

### Q50. What's the risk of agents sharing a conversation/context, and how do you isolate them?

If crew agents share one growing context, they can **contaminate** each other — one agent's verbose
reasoning or an injected instruction (`04` Q39) leaks into another's input, and the shared context
balloons (token cost, lost-in-the-middle, `02` Q14). Isolation: give each agent **only the
structured inputs it needs** (the retriever hands the reasoner *sources*, not its whole chain-of-
thought, `04` Q15), scope each agent's context to its job, and pass **labeled data** between them
rather than raw transcripts. Clean, minimal, structured handoffs keep agents from polluting one
another and keep the injection blast radius contained to one hop.

---

### Q51. How would you add a new specialist agent to an existing crew safely?

Treat it like any change in a regulated system. Define its **narrow responsibility** and the
**structured inputs/outputs** it exchanges with the crew (`04` Q15), give it **least-privilege**
tool access (`05` Q18), slot it into the **orchestration** so its place in the flow is explicit and
auditable (`04` Q48), add **eval cases** covering its behavior and failure modes (`04` Q25, `06`
Q27), and ensure a **reviewer/compliance** check still gates anything it affects (`04` Q16). Then
roll it out under change control (`10` Q18). The discipline mirrors onboarding a new domain (`12`
Q28): additive, scoped, tested, and governed — a new agent expands capability without widening the
failure or compliance surface uncontrolled.

---

### Q52. When is a single well-designed prompt better than an agent at all?

Often — the agent machinery (loops, tools, multi-step) is overhead you shouldn't pay unless the task
needs it (`04` Q31). A single prompt + retrieval (a plain RAG chain, `04` Q1) is better when the
task is "retrieve relevant context and answer," with no decisions, tools, or iteration required —
which describes the *majority* of straightforward questions. The engineering judgment: start with
the simplest thing that works (prompt/chain), and escalate to an agent only when you hit a real need
for *decisions* (retrieve again? which tool? abstain?). Reaching for an agent by default is how you
end up with the over-engineering smell (`04` Q31); reaching for it when decisions genuinely arise is
when it earns its cost.

---

### Q53. How do you bound the *total* cost of an agent run, not just per-step?

Per-step caps (iteration limit, per-call tokens, `04` Q8) don't alone bound the *whole* run — many
cheap steps still add up. Bound the total with: a **run-level token/cost budget** (stop and escalate
if exceeded), a **wall-clock timeout** on the whole run, a **max-tool-calls** ceiling, and **within-
run caching** so repeats don't re-spend (`04` Q45). The run should **fail safe** when it hits a
ceiling — escalate to a human or return "couldn't complete within limits," never silently keep
burning budget (`04` Q40). Thinking in *per-run* envelopes, not just per-step, is what keeps a
multi-agent workflow's cost predictable (`04` Q26) rather than discovering a runaway on the bill.

---

### Q54. What's the difference between an agent retrying and an agent looping, and how do you tell them apart?

A **retry** is purposeful — the agent got a transient failure or insufficient result and tries again
with a *changed* approach (wider query, different tool), making progress. A **loop** is pathological —
the agent repeats the *same* action expecting a different outcome, making no progress (`04` Q8).
Tell them apart by tracking **whether state is advancing**: are new chunks retrieved, is the query
being refined, is the validation verdict improving? If iterations repeat without changing state, it's
a loop, and the iteration cap should cut it off and escalate. Designing the agent to *vary its
approach* on each retry (not repeat identically) is what makes retries productive rather than loops
in disguise.

---

### Q55. How would you design an agent to explain its own reasoning to a reviewer?

Not by exposing raw chain-of-thought (informal and unreliable, `04` Q28), but by surfacing the
**auditable trail of actions and evidence**: "I retrieved these sources [cited], the batch record
showed this value [from tool], the SOP requires this [cited], therefore...". The explanation is built
from *verifiable steps* — retrievals, tool results, the validation verdict — presented so a reviewer
can check each against its source (`12` Q35). This is more trustworthy than the model narrating its
"thinking," because the reviewer verifies *what the agent actually used*, not what it *says* it
considered. Explainability for a regulated reviewer means a traceable evidence chain, not a glimpse
into the model's informal reasoning.

---

### Q56. When should an agent escalate to a human vs. to another agent?

Escalate to **another agent** when the task needs *different specialized capability* the current
agent lacks — a compliance check, a different domain's tools (`04` Q5). Escalate to a **human** when
the issue needs *judgment, authority, or accountability* no agent can supply — a safety/compliance
decision, an unresolvable ambiguity, or a genuinely ungroundable question (`04` Q9, `06` Q7). The
distinction: agent-escalation adds *capability*, human-escalation adds *accountability*. For anything
safety- or compliance-relevant, the final escalation is always to a qualified human (`10` Q27) — a
crew of agents can gather and check evidence, but it can't *own* a regulated decision (`10` Q14).

---

### Q57. How do you prevent agents from developing "tunnel vision" on an unproductive approach?

An agent can fixate — repeatedly refining a query that will never find the answer because the content
isn't there (`06` Q21), or pursuing one interpretation of an ambiguous question (`04` Q34). Guards:
the **iteration cap** forces a stop (`04` Q8); the **sufficiency check** should recognize "I'm not
getting closer" and change strategy or abstain (`04` Q37); **clarifying** an ambiguous question early
prevents committing to the wrong reading (`04` Q32); and escalation provides an exit (`04` Q56). The
deeper principle is designing the agent to recognize *lack of progress* as a signal to change
approach or give up — not to keep digging in the same spot. Persistent fruitless effort is a cost
and latency drain that should trip a circuit breaker.

---

### Q58. What makes a multi-agent system genuinely more capable rather than just more complex?

Genuine added capability comes from **specialization and independent verification** that a single
agent can't provide: distinct tools/prompts/data per specialist (a regulatory agent and a
manufacturing agent each expert in their domain, `04` Q5), and a *separate* reviewer checking the
work (separation of duties, `04` Q16). If the "multi-agent" system is just one agent's job split
across several that all share the same context and capability, it's complexity without capability
(`04` Q14). The test: does each agent bring something the others can't, and does the division improve
correctness or safety? If yes, it's genuinely more capable; if it's just more LLM calls doing one
agent's work, it's overhead (`04` Q31).

---

### Q59. How do you design the boundary between what the agent decides and what is hard-coded policy?

Some things must **never** be left to the model's judgment — they're policy, enforced in code around
the agent. Hard-code: RBAC filters (`05` Q10), the requirement that writes need human confirmation
(`05` Q25), the abstention threshold, audit logging, and safety invariants ("an OOS batch is never
reported compliant," `04` Q25). Let the agent decide: which tool to call, whether to retrieve again,
how to phrase a grounded answer (`04` Q38). The principle: **policy and safety are deterministic
guardrails the agent operates *within*; the agent's freedom is bounded by code it cannot override.**
An injection or a reasoning error should be unable to breach a hard-coded policy, because the policy
isn't the model's to decide (`05` Q25).

---

### Q60. What's the difference between an agent that *asks for help* and one that *fails*?

A well-designed agent, on hitting a wall, **escalates gracefully** — "I couldn't ground this,
routing to a specialist/human" (`04` Q56) — which is a *successful* handling of a hard case. A poorly
designed one either **fails hard** (crashes, returns nothing useful) or, worse, **fails silently**
(fabricates to avoid admitting it's stuck, `06` Q42). The design goal is to make "ask for help" the
natural outcome when the agent can't proceed safely — treating escalation as success, not failure
(`06` Q7). In a regulated setting, an agent that knows when to stop and ask is more valuable than one
that always produces *something*; the former fails safe, the latter risks failing dangerously.

---

### Q61. How would you design agents to handle a task that's partially outside their knowledge/tools?

When a task needs something the agent lacks — a tool it doesn't have, a domain it isn't expert in —
it should **recognize the gap and route**, not improvise. Options: escalate to a specialist agent
that *does* have the capability (`04` Q56), request the missing tool/data from a human (`04` Q32), or
abstain on the unanswerable portion while answering what it can (being explicit about the boundary).
The anti-pattern is an agent stretching beyond its tools/knowledge and guessing (`04` Q34). Designing
agents to know the *edges* of their competence — and to hand off rather than overreach — is what
keeps a multi-agent system's division of labor meaningful (`04` Q58) and prevents confident
out-of-depth answers.

---

### Q62. What's the role of a "planner" step, and when is explicit planning worth it?

A planner step has the agent lay out the sub-steps before executing (plan-and-execute, `04` Q22),
rather than deciding each step myopically. It's worth it for **complex, multi-step, multi-domain**
tasks where a coherent overall approach matters and re-deciding every step is costly or incoherent
(`04` Q48). It's *not* worth it for simple tasks — the planning overhead exceeds the benefit, and a
plan can be brittle if reality diverges (`04` Q22). For this platform's structured workflows, the
LangGraph graph often *is* the plan (fixed, auditable, `04` Q43), with local reasoning inside steps —
so explicit LLM planning is reserved for genuinely open-ended tasks where the sequence itself needs
to be figured out, not predetermined.

---

### Q63. How do you keep multi-agent latency acceptable when agents run in sequence?

A sequential crew (retriever → reasoner → compliance → writer, `04` Q6) sums each agent's latency,
which can be slow. Levers: **parallelize** independent agents/sub-tasks where order doesn't require
sequence (`08` Q40), **stream** progress so the wait is visible (`08` Q31), **cache** within the run
(`04` Q45), use **cheaper/faster models** for the lighter specialist steps (`09` Q50), and — most
importantly — **only invoke the full crew when justified** (`04` Q14), keeping simple questions on
the fast single-path. For regulated workflows where multi-agent review is required (`10` Q34),
latency is accepted as the cost of safety, often via the async job pattern (`08` Q16) so it doesn't
block interactive use. Match the orchestration's latency to the task's tolerance (`04` Q27).

---

### Q64. What's the single most important design principle for agents in this platform?

**Bounded autonomy with mandatory grounding and fail-safe escalation.** Unpack it: the agent has
*autonomy* to make decisions (which tool, retrieve again, abstain) but *bounded* by hard-coded policy
it can't override (`04` Q59); every answer must be *grounded* in retrieved evidence and validated
(`04` Q12); and when it can't proceed safely, it *escalates* rather than guesses (`04` Q60). This
single principle generates most of the agent design — iteration caps, validation nodes, human-in-the-
loop, least-privilege tools — because each is an expression of "let it reason freely within safe,
grounded, bounded limits, and stop safely at the edges." It's the agent-layer version of the
platform's whole philosophy: capable, but *prove it or fail safe* (`12` Q47).

---

### Q65. When is a RAG chain the right answer and an agent the wrong one — a decision checklist?

Use a **chain** (retrieve → answer, `04` Q1) when: the steps are fixed, no tool calls are needed, no
decision or branching is required, one retrieval suffices, and self-correction isn't needed. Use an
**agent** only when at least one of those breaks — the task needs a decision (retrieve again? which
tool?), live data via tools, multi-step reasoning, or validate-and-loop self-correction (`04` Q52).
The checklist is essentially: "does the task require *choices* the model must make at runtime?" If no,
a chain is simpler, cheaper, faster, and more auditable (`04` Q31). If yes, an agent earns its
overhead. Defaulting to an agent for everything is the common over-engineering mistake; the
discipline is chain-first, agent-when-decisions-arise.

---

### Q66. How do you reason about reliability when an agent's behavior is non-deterministic?

You engineer reliability at the **system level**, accepting the model's local non-determinism.
Levers: a **deterministic, auditable control flow** (the graph is fixed even if wording varies, `04`
Q43, Q49), **hard-coded guardrails** the model can't breach (`04` Q59), **validation** gating every
answer (`04` Q12), **invariant tests** that hold regardless of phrasing (`04` Q25), and **bounded
behavior** (iteration caps, fail-safe escalation, `04` Q8). The result is a system that's *reliable*
even though a component (the LLM) is probabilistic — because the reliability lives in the
deterministic structure around it, not in expecting the model to be deterministic. "Reliable system,
non-deterministic component" is the achievable goal; "deterministic LLM" is not (`06` Q41).

---

### Q67. What's the difference between an agent that's *capable* and one that's *trustworthy*?

Capability is "can it complete the task?"; trustworthiness is "can you rely on it appropriately,
including when it *shouldn't* act?" A capable-but-untrustworthy agent completes tasks impressively
but occasionally does the wrong one confidently (`04` Q34), overreaches beyond its tools (`04` Q61),
or fails silently (`04` Q60). A trustworthy agent is capable *and* knows its limits — it grounds its
answers, escalates when stuck, stays within policy, and fails safe (`04` Q64). For this platform
trustworthiness dominates: a less capable agent that reliably fails safe is better than a more
capable one that occasionally fails dangerously (`01` Q35). The design optimizes for *trustworthy*
capability — bounded, grounded, honest — not raw capability alone.

---

### Q68. How would you introduce agentic behavior incrementally to an existing RAG chain?

Add decision points *gradually*, not a full agent at once. Start with the chain (`04` Q1); add the
first agentic element where a real decision exists — e.g. a **validate-and-loop** step (if not
grounded, retrieve wider and retry, `04` Q4). Then add **tool use** where live data is needed (`04`
Q7), then **multi-agent** only where separable specialization or independent review justifies it
(`04` Q5). Each addition is gated by the eval set (`06` Q27) and justified by a measured need (`12`
Q57), not added speculatively. This incremental path keeps the system as simple as possible for as
long as possible (`04` Q65), adding agentic complexity only where it demonstrably improves outcomes —
the opposite of starting with an elaborate agent and hoping it's warranted.

---

### Q69. What's the single most important thing to get right about agents here?

**Keeping the agent bounded and grounded — free to reason, but unable to breach safety.** The agent
decides *how* to pursue a grounded answer (tools, re-retrieval, abstention) but operates inside
hard-coded guardrails it cannot override (RBAC, write-confirmation, abstention thresholds, audit,
`04` Q59), always grounds its answer in verifiable evidence (`04` Q12), and escalates rather than
guesses when stuck (`04` Q60). Get that right and the agent is a safe accelerator; get it wrong —
unbounded autonomy, ungrounded answers, silent failure — and it becomes exactly the confident-liar
risk the platform exists to avoid (`06` Q17). Everything else about agents is secondary to this
core: **bounded autonomy, mandatory grounding, fail-safe escalation** (`04` Q64) is the one thing to
get right.
