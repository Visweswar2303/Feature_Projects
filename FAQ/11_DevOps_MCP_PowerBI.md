# 11 — DevOps, MCP & Power BI

Containerization, CI/CD, the Model Context Protocol, and reporting. Full theory in
`EXTERNAL_TOOLS.md`; this is the Q&A view.

---

## Docker

### Q1. What's the difference between an image and a container?

An **image** is a read-only, layered template built from a `Dockerfile`. A **container** is
a running instance of an image. Build once, run many.

### Q2. How does the stack run together?

`docker-compose.yml` declares the services — FastAPI `api`, `chromadb`, `db` — on one
network, so they reach each other by name. `docker compose up` builds and starts all of them.

### Q3. What happens to ChromaDB vectors when the container restarts?

They persist, because the ChromaDB data directory is mounted as a **named volume**
(`chroma-data`) that outlives the container — matching `CHROMA_PERSIST_DIR` in `.env.example`.
Without the volume, restarting would wipe the vectors.

---

## CI/CD

### Q4. GitHub Actions vs GitLab CI/CD — what's the difference?

Same job (automate build/test/deploy on each commit), different hosts. GitHub Actions uses
workflow YAML in `.github/workflows/`; GitLab uses `.gitlab-ci.yml` with stages. The
platform supports both so repos on either host get the same automation.

### Q5. What belongs in the CI pipeline for this project?

Lint → run `pytest` → **run the RAGAS eval set** (regression gate from `06` Q8) → build the
Docker image → deploy. Secrets (OpenAI key, DB password) come from the host's encrypted
secret store, never from code (see `05`).

---

## MCP (Model Context Protocol)

### Q6. What is MCP and why does it exist?

A standard protocol for exposing enterprise tools (ERP batch lookup, regulatory search) to
LLM agents. One protocol → any agent (LangGraph, CrewAI, Foundry-hosted) can call the same
tools without custom glue per framework.

### Q7. MCP tool vs LangChain tool — difference?

A LangChain tool is framework-specific Python. An MCP tool is exposed over the protocol, so
it's **framework- and host-agnostic** — reusable across agents and even across Claude/GPT-4.
In this platform, enterprise tools are exposed via MCP so every agent layer shares them.

### Q8. How does an agent decide to call an MCP tool vs use retrieved context?

The ReAct loop (see `04` Q7): if the question needs live enterprise data (a specific batch's
current status), the agent calls the MCP tool; if it needs document knowledge, it uses RAG
context. Often both.

---

## Power BI

### Q9. Import mode vs DirectQuery?

**Import** caches data inside the `.pbix` (fast, but a snapshot). **DirectQuery** queries the
source live on each interaction (always current, slower). Choose per dashboard based on
freshness vs speed needs.

### Q10. What is DAX and how is it different from SQL?

DAX is Power BI's formula language for **measures** (aggregations evaluated in the filter
context of a visual) — e.g. batch deviation rate, AI-adoption MoM%. SQL queries rows; DAX
computes metrics over the model. Example measures are in `EXTERNAL_TOOLS.md` §2.

### Q11. What does Power BI report on here?

Manufacturing KPIs, quality metrics (deviation rate), sales analytics, inventory, and
**AI adoption** dashboards — connecting to SQL Server, Oracle, and AWS Athena.

---

## Docker (continued)

### Q12. Why containerize this platform at all?

Containers package the app with its exact dependencies, so it runs identically on a laptop,
CI, and production — eliminating "works on my machine." For a platform with many moving parts
(FastAPI, ChromaDB, DB), containers also make the whole stack reproducible with one command and
easy to version, roll back, and scale. Reproducibility is doubly valuable here because it
supports the audit requirement that answers be replayable (`10` Q4).

### Q13. What is a multi-stage Docker build and why use it?

A multi-stage build uses one stage to *build* (compile, install dev dependencies) and a second,
slim stage that copies only the runtime artifacts into the final image. The result is a
**smaller, more secure image** — fewer packages means a smaller attack surface and faster
deploys. It's the standard way to avoid shipping build tools and secrets into production images.

### Q14. How should secrets reach a container — not baked into the image?

Never bake secrets into an image (they persist in layers and leak if the image is shared).
Instead inject them at runtime via environment variables from the orchestrator's secret store,
or mount them from a vault (`05` Q2). The image stays secret-free and portable; the same image
runs in dev (offline, no secret) and prod (secret injected). This mirrors the platform's
`OFFLINE_MODE` design.

---

## CI/CD (continued)

### Q15. Why run the RAGAS eval set in CI, not just unit tests?

Unit tests check code correctness; they can't tell you the *AI quality* regressed. A prompt
tweak, dependency bump, or model change can silently lower faithfulness while every unit test
still passes. Running the RAGAS eval set as a **quality gate** catches that regression before it
ships (`06` Q8) — it's the AI-specific equivalent of a test suite, and the main defense against
silent answer drift (`12` Q7).

### Q16. What is a rollback strategy and why does it matter for an AI platform?

A rollback is the ability to revert quickly to a known-good version when a deploy misbehaves.
It matters acutely for AI platforms because quality regressions can be subtle and only surface
in production (a model or prompt change degrading answers). Versioned, immutable container
images make rollback a fast image swap; combined with the audit log's model/version tagging,
you can both detect the bad version and revert it with confidence.

---

## MCP (continued)

### Q17. What are the parts of an MCP server?

An MCP server exposes **tools** (actions the agent can invoke, e.g. `erp_batch_lookup`),
**resources** (data the host can read), and sometimes **prompts** (reusable templates), over a
standard protocol. The agent's host connects to the server, discovers what it offers, and calls
tools with structured arguments. The value is standardization: define the ERP lookup once, and
every agent framework can use it (Q7).

### Q18. What are the security considerations for exposing enterprise tools via MCP?

Significant — MCP tools are capabilities an LLM can trigger, so an injection could attempt to
abuse them (`05` Q6). Controls: **allow-list** which tools each agent may call, make tools
**read-only by default** and require human confirmation for write/destructive actions, validate
tool arguments strictly, and scope each tool's own backend permissions to least-privilege. The
protocol being standard doesn't make the tools safe — the same authorization discipline as the
rest of the platform applies.

### Q19. How does MCP relate to RBAC and the audit log?

Tool calls must respect the same authorization as retrieval: a user's role limits which tools
and which data those tools may touch (`05` Q5). And every tool call should be recorded in the
audit log alongside retrievals — what tool was called, with what arguments, returning what —
so an AI-assisted answer that used live enterprise data is just as reproducible as one from
documents (`10` Q4). MCP doesn't bypass governance; it participates in it.

---

## Power BI (continued)

### Q20. What AI-adoption metrics would you actually report, and why?

Useful measures: queries per team over time, abstention rate (how often the system safely
declined), faithfulness/relevance trend from the eval set, average latency, cost per query, and
human-escalation rate. Together they answer "is the platform being used, is it trustworthy, and
is it economical?" The abstention and faithfulness trends are especially telling — rising
abstention or falling faithfulness is an early warning of data or model drift (`06` Q13),
visible to leadership on a dashboard rather than buried in logs.

### Q21. When would you *not* use Power BI, and query the data another way?

Power BI excels at interactive business dashboards for human consumption. It's the wrong tool
for: programmatic/real-time consumption (use the API or direct SQL), very large ad-hoc
exploration (Athena over S3, `07` Q5), or embedding analytics inside the application itself.
Choose Power BI when the audience is people looking at trends; choose SQL/Athena/the API when
the consumer is a system or the query is exploratory at scale.

---

## Containers & Orchestration (continued)

### Q22. When does `docker-compose` stop being enough, and what replaces it?

`docker-compose` is great for a single-host dev/demo stack (Q2), but it doesn't do multi-host
scaling, self-healing across nodes, rolling deploys, or autoscaling. When the platform needs to
run across machines, scale the API horizontally for concurrent load (`12` Q2), and survive node
failures, you move to an orchestrator like **Kubernetes**. The services don't change — same
images — but orchestration gains scheduling, service discovery, health-based restarts, and
scaling policies. The signal to switch is "one host can't hold the load or the uptime target."

### Q23. How do you keep the ChromaDB volume safe across deploys and restarts?

The vectors live in a **named volume** decoupled from the container lifecycle (Q3), so
redeploying the app doesn't touch them. Beyond that: the volume should sit on **encrypted
storage** (`05` Q3), have **backups with a separate key**, and — because embeddings are
sensitive (`05` Q14) — be treated as a protected data asset, not scratch space. In orchestrated
deployments this becomes a persistent volume claim with the same encryption and backup
discipline. Losing or exposing this volume is losing/exposing the knowledge base.

---

## CI/CD (continued)

### Q24. What should *fail the build* versus merely warn?

**Fail** (block the deploy): failing unit/integration tests, a RAGAS eval-set regression past
threshold (`06` Q8), a detected secret in the diff (`05` Q2), a critical dependency
vulnerability, or a broken API contract (`08` Q13). **Warn** (surface but don't block): minor
lint issues, small non-regressing metric wiggles, low-severity advisories. The principle: block
on anything that threatens correctness, safety, security, or a client contract; warn on hygiene.
Gating the eval set as a *hard* failure is what makes CI protect answer quality, not just code.

### Q25. How do secrets flow through CI without leaking into logs or artifacts?

Secrets come from the CI host's **encrypted secret store** (GitHub/GitLab secrets), injected as
environment variables only into the steps that need them — never committed, never baked into
images (Q14), never echoed. CI systems mask known secret values in logs, but you still avoid
printing them. For tests, `OFFLINE_MODE` means most of CI needs **no secret at all** (`01` Q13),
shrinking the surface to just the steps that genuinely call external services. Fewer places a
secret exists means fewer places it can leak.

---

## MCP (continued)

### Q26. What are the transport and trust models for an MCP server?

An MCP server can run **locally** (stdio, same host as the agent) or **remotely** (over HTTP),
and the trust model differs: a local server shares the host's trust; a remote one crosses a
network boundary and needs authentication, TLS, and authorization on every call (`05` Q4). For
enterprise tools touching ERP/LIMS, the remote model with full auth is the norm, and the tool's
own backend permissions must be least-privilege (`05` Q18). The protocol standardizes the
*interface*; it doesn't grant trust — each deployment secures the transport appropriately.

### Q27. How do you version MCP tools without breaking agents that depend on them?

Same discipline as API versioning (`08` Q13): changing a tool's arguments or return shape can
break every agent that calls it. So evolve tools additively (new optional arguments, not
renamed/removed ones), version the tool when a breaking change is unavoidable, and keep the old
version available while agents migrate. Because MCP tools are shared across agent frameworks
(Q7), a breaking change has wide blast radius — stability of the tool contract is as important as
the agent code that uses it.

---

## Power BI (continued)

### Q28. How do you keep a Power BI dashboard from leaking data across roles?

Dashboards must honor the same access model as the rest of the platform (`05` Q5) — a sales
viewer must not see R&D metrics. Power BI enforces this with **row-level security (RLS)**: roles
defined in the model filter the data each user sees. The discipline mirrors RBAC-before-retrieval
— restrict at the data layer, not by hiding visuals. And the underlying sources (SQL/Athena)
should themselves enforce least-privilege, so the dashboard can't query what its service account
shouldn't reach. Reporting is another place confidential data can escape if access isn't scoped.

### Q29. How does reporting latency relate to the Import vs DirectQuery choice at scale?

Import mode is fast to interact with (data is pre-cached) but the cache goes stale and large
models bloat the `.pbix`; DirectQuery is always current but each interaction hits the source,
so a slow or busy database makes the dashboard sluggish and adds load (Q9). At scale the usual
answer is **hybrid/aggregations** — import summarized aggregates for snappy top-level views, and
DirectQuery to the detail only when a user drills in. Pointing heavy analytical queries at
**Athena** rather than the transactional DBs (`07` Q5) keeps reporting from degrading the
systems that serve live answers.

---

## Observability (continued)

### Q30. What's the difference between logs, metrics, and traces, and why do you need all three?

- **Logs** — discrete event records ("request X retrieved chunks Y"). Good for *what happened*.
- **Metrics** — aggregated numbers over time (p95 latency, faithfulness, cost/query). Good for
  *trends and alerts* (`12` Q17).
- **Traces** — one request's full path across components, tied by a correlation ID (`08` Q22).
  Good for *why this specific request was slow/wrong*.

You need all three because they answer different questions: metrics tell you *something* is wrong
and alert you, traces tell you *where* in the request, logs tell you the *detail*. For this
platform the audit log is a specialized, compliance-grade log; observability adds the metrics and
traces that keep it healthy and debuggable (`06` Q13).

### Q31. How do you monitor LLM-specific health that normal APM tools miss?

Standard APM watches latency, errors, CPU — but misses *answer quality*, which is the thing that
matters here. LLM-specific monitoring adds: **faithfulness/relevance trends** on a scheduled eval
run, **abstention rate**, **token usage and cost per query**, **cache hit rate**, **tool-call
success/failure**, and **injection-screen hits**. These surface problems invisible to infra
monitoring — a model drifting toward hallucination shows perfect uptime and latency while quietly
getting *less trustworthy* (`09` Q27). Monitoring the *quality* signal alongside the *infra*
signal is what fits an AI platform.

---

## Deployment & Scaling (continued)

### Q32. How do you do a zero-downtime deploy of a change that affects answers?

Combine **rolling/blue-green deployment** (new version runs alongside old, traffic shifts
gradually) with the **eval-set gate** (the new version already passed quality checks in CI, `11`
Q24) and **fast rollback** (`11` Q16). For changes that touch the corpus or embeddings, pair it
with the blue-green *index* switch (`07` Q25) so retrieval flips atomically to a verified store.
The combination means users never hit a half-deployed or quality-regressed state, and if something
slips through, you revert in seconds. Zero-downtime is about *correctness continuity*, not just
uptime — especially here, where a bad answer is worse than a brief error.

### Q33. What stateful components make scaling this platform harder than a stateless web app?

A stateless API scales trivially (add replicas). The hard parts are the **stateful** stores: the
**vector store** (sharding/replicating ChromaDB or moving to a managed vector DB as it grows,
`12` Q2), the **relational DB** (read replicas, connection limits), **caches** (shared vs.
per-instance — a per-instance semantic cache has lower hit rates), and **agent state/checkpoints**
(`04` Q21) which must be accessible across instances. Scaling is mostly a *data-tier* problem;
the stateless API layer is the easy part. Recognizing which components hold state tells you where
the real scaling work is.

---

## MCP (continued)

### Q34. How does MCP compare to just giving the LLM direct API access via function calling?

Function calling wires tools **per framework, per app** — you reimplement the ERP lookup for each
agent. MCP standardizes the tool as a **server** any MCP-capable host can discover and call (`11`
Q7), so you define it once and reuse it across LangGraph, CrewAI, Foundry, even different model
vendors. The trade-off: MCP adds a protocol/server layer, slight overhead for a single app. The
payoff grows with *reuse* — in a platform with multiple agent frameworks sharing enterprise tools,
MCP's "define once, use everywhere" wins; for one app with one tool, direct function calling is
simpler.

---

## Power BI (continued)

### Q35. How do you keep Power BI reports consistent with the platform's audited numbers?

A risk: a Power BI dashboard computes a KPI one way (its DAX measure, `11` Q10) while the platform
or a regulatory report computes it another — two "truths" that disagree. Keep them consistent by
sourcing from the **same governed data** (the audited tables/Athena, not a side extract), defining
each metric **once** where possible, and documenting the measure logic so it matches the official
definition (e.g. the SCV/deviation-rate rules). In a regulated setting, a dashboard number that
silently diverges from the audited number is a governance problem — reporting must reflect the
same source of truth the rest of the platform is held to.

---

## Infrastructure as Code & Environments (continued)

### Q36. Why manage infrastructure as code, and what does it buy a regulated platform?

Infrastructure as code (IaC) means defining servers, networks, and config in version-controlled
files rather than by hand. It buys **reproducibility** (the same environment rebuilt identically,
echoing the container benefit, Q12), an **audit trail** of every infrastructure change (who
changed what, when — valuable for compliance, `10` Q18), easy **rollback** of infra changes, and
consistent **dev/staging/prod** parity. For a regulated platform, "how is production configured?"
having a version-controlled, reviewable answer is itself a control — manual, undocumented infra is
the opposite of the traceability the whole system aims for.

### Q37. How do you keep dev, staging, and production consistent yet appropriately isolated?

Use the **same images and IaC** across environments so behavior is consistent (Q12, Q36), but with
**environment-specific config and strict data isolation**: dev/staging must never use real patient
data (`05` Q34), secrets differ per environment (`11` Q25), and production is locked down hardest.
The goal is *consistency of behavior* (so a bug caught in staging reproduces in prod) with
*isolation of data and access* (so a staging mistake can't touch production data). Offline mode
(`01` Q13) helps dev/staging run realistically without real credentials or data — consistent
code paths, safe data.

---

## CI/CD (continued)

### Q38. How do you version and promote a change from commit to production, step by step?

A typical promotion path: **commit** → CI runs lint, tests, and the **eval-set gate** (`11` Q24)
→ build a **versioned, immutable image** (Q13) → deploy to **staging** and run integration/smoke
tests → **promote the same image** to production via rolling/blue-green (`11` Q32) → monitor
(`11` Q31) with fast rollback ready (`11` Q16). The same artifact moves through each stage (no
rebuilds that could introduce drift), and each gate can stop it. For regulated changes, this path
*is* the change-control evidence (`10` Q25) — versioned, tested, documented, reversible.

### Q39. What's the risk of flaky tests or a flaky eval set in CI, and how do you handle it?

Flakiness — tests/eval that pass or fail nondeterministically — is corrosive: it trains the team
to ignore red builds, so a *real* regression slips through. For the **eval set** specifically,
LLM-based metrics can be noisy (`06` Q32), so handle it with: low/zero temperature for determinism
(`09` Q30), thresholds with sensible tolerance bands rather than exact matches, deterministic
offline stand-ins where possible (`01` Q13), and investigating (not just re-running) any flaky
gate. A trustworthy CI gate must be stable enough that red *always* means "stop" — otherwise the
quality gate quietly stops gating.

---

## MCP (continued)

### Q40. How do you monitor and audit MCP tool usage across many agents?

Because MCP tools are shared capabilities touching enterprise systems (`11` Q7, Q18), their usage
must be observable and audited centrally: log **every tool call** (which agent, which user's
authority, arguments, result, latency, success/failure) into the audit trail (`11` Q19), monitor
**call volume and failure rates** per tool (`11` Q31), and alert on anomalies (a tool suddenly
called far more, or with unusual arguments — possible abuse or an agent loop, `05` Q23). Centralized
tool telemetry is what lets you answer "what did the agents *do* in the enterprise systems?" —
which, for tools that can read regulated data or take actions, is as important as answer quality.

### Q41. What happens when an MCP tool's backend system is slow or unavailable?

The agent calling it faces an execution error (`04` Q36), and the failure must propagate *safely*:
the tool returns a clear error (not a fabricated result), the agent handles it gracefully — retry
with backoff for transient issues, degrade or abstain if the data is essential (`04` Q40), never
invent the missing data. Timeouts and circuit breakers (`08` Q18) stop a slow backend from hanging
the whole workflow. For this platform the non-negotiable is that an unavailable ERP/LIMS tool
produces an honest "couldn't retrieve live data," never a plausible guess — the fail-safe property
extends through the tool layer.

---

## Power BI (continued)

### Q42. How do you keep dashboards performant as data volume grows into the billions of rows?

Big data breaks naive dashboards. Levers: **pre-aggregate** (compute summaries upstream so the
dashboard reads small aggregate tables, not raw rows), use **Athena/columnar stores** for the
heavy historical data rather than the transactional DBs (`07` Q5), apply **incremental refresh**
(only load new/changed partitions, echoing incremental ingestion, `07` Q20), and the
**aggregations + drill-through** hybrid (`11` Q29). The principle mirrors retrieval: don't make the
consumer process everything — put the *right summarized slice* in front of it, and reach for detail
only on demand. Performance at scale is an architecture choice, not a Power BI setting.

---

## Reliability & Operations (continued)

### Q43. What are SLOs/SLIs, and what would you set for this platform?

An **SLI** is a measured indicator (e.g. p95 latency, availability, error rate); an **SLO** is the
target you commit to for it. Sensible ones here: availability of `/ask`, p95 latency per path
(`12` Q27), error rate, and — AI-specific — a floor on faithfulness and a bound on abstention rate
(`11` Q31). SLOs turn "is it healthy?" into measurable commitments and justify alerting thresholds
(`12` Q17). The AI twist is that a pure-infra SLO (uptime, latency) is insufficient — a platform
can be 100% available while quietly answering worse, so **quality SLOs** belong alongside the
infra ones. What you promise should include *trustworthiness*, not just *responsiveness*.

### Q44. How do you plan capacity when LLM/embedding costs scale with usage, not just infra?

Unlike a normal app where cost is mostly fixed infra, here a big chunk scales *per query* (LLM/
embedding tokens, `09` Q16). Capacity planning must therefore model **cost-per-query × query
volume**, not just server count — and the levers are different: caching reduces per-query cost
(`12` Q22), not just load. Plan with cost alerts and quotas (`08` Q30) so usage growth doesn't
produce a surprise bill, and forecast spend alongside traffic. The mental shift: "scaling" here
means scaling *variable cost* as much as *infrastructure* — a 10× traffic increase is a 10× token
bill, which is a planning fact infra-only capacity models miss.

---

## Containers & Config (continued)

### Q45. How do you manage configuration across the many env vars this platform uses?

The platform is config-driven (`RAG_*`, `OFFLINE_MODE`, model names, thresholds, `05` Part C), so
config management matters. Principles: **validate config at startup** (via pydantic-settings, `05`
Q2) so a bad value fails fast rather than mid-request; keep **secrets separate** from ordinary
config (`05` Q2); version non-secret config as code (`11` Q36); and keep **env-specific values**
(dev/staging/prod) separate from shared ones (`11` Q37). For a regulated system, config that
affects answers (thresholds, model, retrieval params) is also under **change control** (`10` Q18) —
a threshold change is an output-affecting change, logged and tested like any other.

### Q46. Why validate configuration at startup rather than discovering problems at request time?

A missing or malformed config value discovered mid-request causes a confusing runtime failure for a
user; discovered **at startup** it fails the deploy loudly and immediately, before any traffic. So
the platform validates config on boot (`11` Q45) — required values present, types correct, modes
coherent (e.g. online mode has a key, `01` Q13). This is fail-fast applied to configuration: a
deploy with broken config should never *start serving*, because a half-configured AI system can
fail in subtle, unsafe ways (wrong model, disabled guardrail). Catch it at boot, not from a user's
bad answer.

---

## MCP (continued)

### Q47. How do you test an MCP tool in isolation from the agents that use it?

An MCP tool is a well-defined interface (`11` Q17), so it's testable on its own: call it directly
with known arguments and assert on its outputs and error behavior — no agent/LLM needed. Test the
unhappy paths too (bad args, backend down, `04` Q36) since those are what agents must handle
gracefully (`11` Q41). Isolating tool tests from agent tests mirrors keeping routes thin and
logic in services (`08` Q7): the tool's correctness is verified deterministically, and the agent's
*use* of it is tested separately. This separation makes failures easy to localize — a broken tool
vs. an agent misusing a working tool are very different fixes.

---

## Power BI (continued)

### Q48. How do you ensure a reported metric means the same thing everywhere it appears?

Metric definitions drift — "deviation rate" computed one way in a dashboard, another in a report,
a third in an answer — producing contradictory "truths" (`11` Q35). Prevent it with a **single
source of definition**: compute the metric once in a governed layer (a shared DAX measure, a
database view, or upstream in the data model) and reference it everywhere, rather than re-deriving
it per surface. Document the definition so it matches the official/regulatory meaning. In a
regulated setting, two dashboards disagreeing on a KPI isn't just confusing — it's a governance
defect, because stakeholders can't tell which number is authoritative. Define once, reuse
everywhere.

---

## Deployment & Reliability (continued)

### Q49. What's the difference between horizontal and vertical scaling, and which fits which component here?

**Vertical** = a bigger machine (more CPU/RAM); **horizontal** = more machines. The stateless **API**
scales horizontally with ease (add replicas behind a load balancer, `11` Q22) — the natural fit for
concurrent query load. **Stateful** components are harder (`11` Q33): the vector/relational stores
may scale vertically first (bigger box) then need sharding/replication or a managed service as they
grow. The **LLM** is typically a hosted/shared capability you scale by concurrency limits and
caching, not by adding your own machines. Matching the scaling mode to the component — horizontal
for stateless, careful sharding for stateful — is the core of scaling this architecture (`12` Q2).

### Q50. How do you test disaster recovery, and why isn't "we have backups" enough?

A backup you've never restored is an untested assumption, not a recovery plan (`05` Q37). Disaster-
recovery testing actually **performs a restore** into a clean environment and verifies the system
comes back correctly — data intact, vector store consistent with the relational store (`07` Q23),
audit log complete and verifiable (`05` Q7). You measure **RTO** (how long to recover) and **RPO**
(how much data you can lose) against requirements. For a regulated platform, provable recoverability
is also a compliance concern — records must be *enduring and available* (`10` Q8). "We have backups"
answers "do copies exist?"; DR testing answers the real question, "can we actually get back to a
working, correct, compliant state?"

---

## CI/CD & Quality (continued)

### Q51. How do you prevent the eval set from becoming stale or gamed over time?

An eval set can rot: it stops reflecting real queries (`06` Q32), or the system gets implicitly
"tuned to the test" so metrics look good while production doesn't. Prevent it by **refreshing from
production** (add real failures and representative new queries, `06` Q38), **holding out** some cases
the team doesn't tune against (a true test set), **growing adversarial coverage** (`06` Q25), and
periodically **auditing** whether eval performance still tracks human-judged quality (`06` Q37).
Treating the eval set as a living, governed asset — not a fixed file written once — is what keeps it
a trustworthy gate (`11` Q24). A stale or gamed eval set gives false confidence, which is worse than
no eval set because you'll *believe* the green.

### Q52. What belongs in a deployment runbook for this platform?

A runbook captures the operational knowledge for deploying and recovering so it doesn't live only in
someone's head. For this platform: the **promotion steps** (`11` Q38), **rollback procedure** (`11`
Q16), **health/readiness checks** to confirm a good deploy (`08` Q8), **what to monitor** post-deploy
and alert thresholds (`11` Q31), **DR/restore steps** (`11` Q50), and **incident response** pointers
(`06` Q26, `05` Q31). For regulated change this doubles as evidence of a controlled process (`10`
Q18). The value shows at 3 a.m. during an incident — a runbook turns "who knows how to roll this
back?" into a documented, repeatable procedure anyone on call can follow.

---

## MCP & Integration (continued)

### Q53. How do you handle MCP tool authentication and authorization on behalf of a user?

A tricky point: when an agent calls an MCP tool to fetch, say, a batch record, *whose* authority
applies? The tool must act with the **calling user's** permissions, not a blanket agent identity,
or RBAC is bypassed (`11` Q19, `05` Q41). Patterns: propagate the user's identity/scope through to
the tool call so the backend enforces *their* access, and keep the tool's own service credential
least-privilege as a ceiling (`05` Q18). The principle mirrors RBAC-before-retrieval: a tool should
never let a user reach data through the agent that they couldn't reach directly. Authorization must
flow through the tool layer, not stop at the API edge.

---

## Power BI & Reporting (continued)

### Q54. How do you report on AI quality to stakeholders who don't understand faithfulness or RAGAS?

Translate technical metrics into **outcomes stakeholders care about** (`11` Q20). Instead of
"faithfulness 0.92," show "answers grounded in cited sources: 92%, trending up"; instead of
"abstention rate," show "questions the system safely declined rather than guessing." Pair the
numbers with the *why it matters* (trust, risk reduction, `01` Q22). A leadership dashboard should
answer "is it being used, is it trustworthy, is it economical?" (`11` Q20) in plain terms, with the
technical metrics available beneath for those who want them. The skill is making the platform's
*safety and trust* properties visible to non-technical decision-makers without dumbing them into
meaninglessness — the abstention and grounding rates are the trust story, told plainly.

---

## Deployment & Operations (continued)

### Q55. How do you roll out a risky change gradually rather than all at once?

**Progressive delivery**: expose the change to a small slice first and widen only if it's healthy.
Techniques — **canary** (route a small % of traffic to the new version, watch metrics, then ramp),
**feature flags** (turn the change on for a subset, off instantly if it misbehaves), and
**shadow/dark launch** (run the new path alongside the old without serving its results, comparing
quality). For an AI change, "healthy" includes quality metrics (faithfulness, abstention), not just
infra (`11` Q31). Gradual rollout limits blast radius: if the change degrades answers, few users are
affected and rollback is quick (`11` Q16). It pairs with the eval-set gate — CI proves it's good *in
test*, progressive delivery confirms it *in production* at low risk.

### Q56. What's the difference between monitoring and alerting, and how do you avoid alert fatigue?

**Monitoring** collects and displays signals continuously (dashboards, `12` Q44); **alerting** proactively
notifies someone when a signal crosses a threshold. Alert fatigue — too many low-value alerts — is
dangerous because it trains responders to ignore them, so a *real* alert gets missed. Avoid it by
alerting only on **actionable, meaningful** conditions (a faithfulness drop, an availability breach,
a cost anomaly, `12` Q17), tuning thresholds to reduce noise, routing by severity, and reviewing/
pruning alerts that fire often but rarely matter. The goal: every alert means "a human should look
*now*," and everything else lives on a dashboard to be checked, not pushed. Fewer, better alerts beat
many ignored ones.

---

## CI/CD & Quality (continued)

### Q57. How do you test the parts of the system that call external services (LLM, ERP) in CI?

You don't want CI depending on live external services (flaky, costly, credentialed). Approaches:
**offline mode** with deterministic stand-ins for the LLM/embedder (`01` Q13), **mocks/stubs** for
tools and external APIs returning known responses, and **recorded fixtures** (real responses captured
once, replayed in tests). This makes CI deterministic, fast, and credential-free (`11` Q25), while
still exercising the real code paths (`08` Q14). Reserve tests against *live* services for a separate,
limited integration stage (`11` Q38). The principle: unit/integration tests should prove *your* code
is correct independent of external services' availability — isolate the externals so a provider
outage doesn't fail your build.

### Q58. What belongs in a pre-deployment checklist for a regulated AI platform?

A gate before production: tests and the **eval-set quality gate** pass (`11` Q24); **security
checks** pass (RBAC, injection, secrets scan, `05` Q50); the change is under **change control** with
documentation (`10` Q18); **rollback** is ready and tested (`11` Q16); **monitoring/alerting** is in
place for the new change (`11` Q56); and for output-affecting changes, **sign-off** by the
accountable role. This checklist doubles as compliance evidence that the deployment was controlled
(`10` Q25). The regulated twist over a normal deploy checklist is the addition of *quality gating*,
*change-control documentation*, and *sign-off* — reflecting that shipping a change to a regulated AI
system is itself a governed event, not just an engineering push.

---

## MCP & Integration (continued)

### Q59. How do you handle MCP tool errors, timeouts, and retries consistently across agents?

Define the error-handling contract **at the tool layer** so every agent gets consistent behavior: a
tool returns **structured errors** (not exceptions that crash the agent), enforces its own
**timeouts** (`08` Q18), and signals whether an error is **retryable** (transient) or **terminal**
(bad request). Agents then follow a standard policy — retry transient errors with backoff, surface
terminal ones, degrade or abstain if the data was essential (`04` Q40, `11` Q41). Centralizing this
in the tool/protocol layer (rather than each agent reinventing it) keeps behavior uniform and
auditable (`11` Q40), and means a flaky backend produces predictable, safe degradation across the
whole platform rather than ad-hoc failures per agent.

---

## Power BI & Reporting (continued)

### Q60. How do you make a report trustworthy enough to use in a regulated context?

A regulated report needs the same properties as a regulated answer: **traceable to a governed source
of truth** (same audited data the rest of the platform uses, `11` Q35), **consistent metric
definitions** so numbers don't contradict other surfaces (`11` Q48), **access-controlled** so it
doesn't leak across roles (`11` Q28), **reproducible** (you can show how a figure was derived and as
of when), and **current** (clear on data freshness, `11` Q29). A pretty dashboard built on an
ungoverned side-extract with ad-hoc metric logic is not trustworthy no matter how good it looks.
Trustworthy reporting is reporting held to the *same governance* as the platform's answers —
sourced, defined once, access-controlled, reproducible — because in pharma a report can drive
decisions just as an answer can.

---

## Reliability & Operations (continued)

### Q61. How do you decide what to automate vs. keep as a manual operational step?

Automate what's **repeatable, frequent, and safe to automate** — builds, tests, deploys, rollbacks,
monitoring (less human error, faster, auditable, `11` Q36). Keep **manual** (or human-gated) what
needs **judgment or accountability** — approving a regulated change (`10` Q18), deciding to roll back
during an ambiguous incident, sign-off on output-affecting changes (`11` Q58). The principle mirrors
the platform's own agent/human split (`04` Q59): automate the deterministic mechanics, keep humans in
the loop for judgment and accountability. Over-automating a decision that needs human judgment is as
risky as under-automating a mechanical step is wasteful — match automation to whether the step is
*mechanical* or *judgmental*.

### Q62. What's the operational risk of the vector store and how do you mitigate it?

The vector store is **stateful, sensitive, and on the critical path** — if it's slow, answers are
slow; if it's down, answers fail (`08` Q43); if it's lost, the knowledge base is gone; if it's
exposed, confidential data (and invertible embeddings, `05` Q14) leak. Mitigations span reliability
and security: **encrypted, backed-up persistent storage** (`11` Q23), **restore testing** (`11`
Q50), **health checks** so a bad store is detected (`08` Q41), **monitoring** of its latency/
availability (`11` Q31), and a **scaling plan** for growth (`11` Q33). It's the component where
reliability and security concerns converge most sharply, so it gets the most operational attention —
losing or exposing it is among the worst outcomes for the platform.

---

## CI/CD & Quality (continued)

### Q63. How do you prevent configuration drift between environments and over time?

Configuration drift — environments or instances diverging from their intended state — causes
"works in staging, breaks in prod" and unreproducible issues. Prevent it with **infrastructure and
config as code** (the intended state is versioned and applied consistently, `11` Q36, Q45), **startup
validation** so a drifted/bad config fails fast (`11` Q46), **immutable deployments** (rebuild from
the versioned image rather than mutating running instances, `11` Q13), and **environment parity**
(same images, config-only differences, `11` Q37). For a regulated system, drift is also a compliance
risk — if production doesn't match its validated, documented state (`10` Q32), the validation no
longer applies. Codified, validated, immutable configuration is how you keep reality matching
intention.

### Q64. What's the role of smoke tests after deployment, distinct from the CI test suite?

CI tests prove the code is correct *before* deploy (`11` Q24); **smoke tests** prove the system works
*in the deployed environment immediately after* — a few critical end-to-end checks (can it answer a
known question? is the vector store reachable? does `/health` pass?, `08` Q8) run against the live
deployment. They catch environment-specific problems CI can't see: bad config in prod (`11` Q63), a
missing secret, an unreachable dependency. Smoke tests are the "did the deploy actually work *here*"
gate in the promotion path (`11` Q38), complementing "is the code correct" (CI) and "does it stay
healthy" (monitoring). Quick, shallow, and in-environment — they fail a bad deploy fast before it
serves users.

---

## MCP & Integration (continued)

### Q65. How do you prevent an MCP tool from becoming a bottleneck or single point of failure?

A heavily-used MCP tool (ERP lookup) can bottleneck every agent that depends on it (`11` Q41). Keep
it from becoming a choke point or SPOF: **timeouts and circuit breakers** so a slow tool doesn't hang
workflows (`11` Q59), **caching** of stable tool results within/across runs (`04` Q45), **graceful
degradation** when it's unavailable (abstain on the live-data portion rather than failing wholesale,
`04` Q40), and **redundancy/health-checking** of the tool's backend where availability is critical.
The design treats external tools as *unreliable dependencies* (they will be slow or down sometimes,
`11` Q41) and insulates the platform from their failures — so one flaky enterprise system can't take
down the whole answer path.

---

## Power BI & Reporting (continued)

### Q66. How do you keep reporting in sync with a constantly-updating platform?

The platform's data changes continuously (ingestion, new answers, metrics), and reports must reflect
a *coherent, defined* view of it, not a stale or inconsistent snapshot. Keep them in sync with:
**scheduled/incremental refresh** matched to how fast the underlying data changes (`11` Q29, `07`
Q31), **clear data-as-of labeling** so consumers know the freshness, sourcing from the **governed
source of truth** so reports and answers agree (`11` Q35), and **consistent metric definitions**
(`11` Q48) so a number means the same thing as the platform evolves. The goal is that a report is a
*trustworthy, timestamped view* of the current governed state — never silently stale, never computed
differently from the authoritative numbers the rest of the platform uses (`11` Q60).

---

## Operations Philosophy (continued)

### Q67. What's the single most important operational practice for this platform?

**The eval-set quality gate in CI** (`11` Q24) — because it's what keeps answer quality from silently
regressing as code, prompts, models, and data change (`06` Q27). Normal ops practices (monitoring,
rollback, IaC) are necessary but generic; the eval gate is the AI-specific practice that catches the
failure mode unique to this platform — a change that passes all code tests while quietly making
answers worse (`11` Q15). Without it, you ship quality regressions blind; with it, every change must
prove it didn't degrade grounding, faithfulness, or safety before reaching users. If you could keep
only one operational practice beyond basic deployment hygiene, it's the one that gates on *answer
quality*, because that's the thing that actually matters and the thing ordinary testing misses.

### Q68. How do DevOps practices for an AI platform differ from a normal web app?

The infra practices overlap (containers, CI/CD, monitoring, IaC), but AI adds concerns a normal app
lacks: **quality gating** on non-deterministic output (eval sets, not just unit tests, `11` Q24);
**cost scaling with usage** not just infra (per-query token cost, `11` Q44); **quality monitoring**
alongside infra monitoring (faithfulness/abstention, not just latency/uptime, `11` Q31); **silent
drift** from model/data changes (`06` Q13); and **change control over prompts/models/data** as
output-affecting (`10` Q42, Q25). The mental shift: in a normal app, "it runs and passes tests"
means "it works"; in an AI platform, it can run, pass code tests, and still answer *worse* — so
DevOps must watch *quality and cost*, not just *correctness and uptime*. Same tools, expanded
concerns.

---

## MCP & Integration (continued)

### Q69. How does MCP fit the platform's overall architecture philosophy?

MCP embodies the platform's **"shared, governed capability"** philosophy (`01` Q40) applied to tools.
Just as retrieval, audit, and RBAC are built once and shared across uses, MCP lets enterprise tools
(ERP/LIMS lookups) be **defined once and reused** across every agent framework (`11` Q7) — one
protocol, consistent governance (auth, least-privilege, auditing, `11` Q18, Q40), no per-framework
glue. It also fits the **least-privilege, auditable** security model (tools allow-listed, scoped,
logged, `05` Q25) and the **fail-safe** ethos (tool failures degrade safely, `11` Q41). MCP isn't a
bolt-on integration trick; it's the tool layer expressed in the same principles as the rest of the
platform — shared, governed, secured, and observable — which is why it's the chosen way to expose
enterprise capabilities to agents.

---

## Power BI & Reporting (continued)

### Q70. What's the through-line that makes reporting trustworthy in this platform?

The same governance that makes *answers* trustworthy, applied to *reports*: sourced from the
**governed source of truth** (not side-extracts, `11` Q35), **metrics defined once** so numbers don't
contradict across surfaces (`11` Q48), **access-controlled** so reports don't leak across roles (`11`
Q28), **reproducible** (you can show how a figure was derived and as of when, `11` Q66), and **kept
current** with clear freshness (`11` Q29). A report in a regulated setting can drive decisions just
like an answer can (`11` Q60), so it's held to the same standard — grounded in authoritative data,
consistent, access-controlled, and reproducible. The through-line across the whole platform, answers
and reports alike: **trust comes from governed, traceable, consistent grounding in authoritative
sources**, never from a polished surface over ungoverned data.

---

## Wrap-up

### Q71. If you had to name the one thing DevOps/ops must protect above all for this platform, what is it?

**The chain of trust from source document to delivered answer** — ensuring that what's deployed is
grounded, quality-gated, access-controlled, auditable, and hasn't silently drifted. Concretely that
means: the eval gate holds (quality, `11` Q67), deployments are versioned and reproducible (`11`
Q36), the vector store and audit log are protected and recoverable (`11` Q62, Q50), monitoring
catches drift and anomalies (`11` Q31), and changes are controlled (`10` Q18). Ops isn't just
keeping the service up — it's keeping the service *trustworthy*: a platform that's available but
quietly answering worse, or running an unvalidated change, or with an exposed data store, has failed
operationally even at 100% uptime. Protecting the trust chain, not just the uptime, is the ops
mission (`12` Q52).
