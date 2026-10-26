# 08 — FastAPI Backend

The API layer that fronts the whole platform.

---

### Q1. What is FastAPI's role here?

It's the "front door" — it receives a user's question over HTTP, calls the RAG pipeline and
the LangGraph agent, and returns a grounded JSON answer. Think of it as the waiter between
the outside world and the AI "kitchen".

> **Implemented in this project:** `services/api/main.py` defines `/health`, `/ingest`,
> `/search`, `/ask`, `/drugs/{name}/interactions`. `/ask` is the main entry point.

---

### Q2. What is ASGI and why does it matter for an AI API?

ASGI is the async server interface FastAPI runs on (via uvicorn). It matters because LLM and
retrieval calls are **slow I/O** — async lets one server handle many concurrent requests
while they wait, instead of blocking. Scale with multiple workers behind a reverse proxy.

---

### Q3. When should an endpoint be `async def` vs `def`?

- `async def` when you `await` network I/O (LLM calls, DB queries) — lets the event loop
  serve other requests meanwhile.
- plain `def` for CPU-bound or blocking-library work — FastAPI runs it in a threadpool.
- **Gotcha:** a blocking call inside an `async def` stalls the whole event loop. Offload it.

---

### Q4. What is dependency injection and why use it?

A way to supply shared resources (the vector store client, DB connections) to routes without
recreating them each request. Expensive objects are built once and reused.

> **Implemented in this project:** a `store()` helper lazily creates **one** shared
> `VectorStore` and reuses it across requests (per the modules guide).

---

### Q5. How does FastAPI validate input, and why does that matter for security?

Request bodies are declared as Pydantic models (e.g. `AskRequest` with `question: str`).
FastAPI auto-validates and returns a 422 on malformed input — rejecting bad data **at the
boundary** before it reaches the AI logic. This is the first line of defense (see `05`).

---

### Q6. How do you add audit logging to every request?

Middleware that records request ID, user, timing, and outcome — plus the business-level
`audit_log` write in the agent flow (see `04`/`05`). Essential for the GxP audit trail.

---

### Q7. Why keep routes "thin"?

A route should parse input, call a service function, and return. All AI logic lives in
`services/`, not in the route body — this keeps the API testable, the logic reusable, and
the audit/security concerns in one place.

---

### Q8. What does `/health` do and why does every service need one?

`/health` returns a cheap "I'm alive" (and often "my dependencies are reachable") response.
It exists for **operations, not users**: load balancers use it to decide whether to route
traffic, orchestrators (Docker/Kubernetes) use it to restart unhealthy containers, and
monitoring uses it for uptime alerts. A good health check verifies critical dependencies
(vector store reachable?) without doing expensive work on every poll.

> **Implemented in this project:** `/health` is defined in `services/api/main.py` alongside
> the business endpoints.

---

### Q9. How should the API return errors to the client?

Use **HTTP status codes that mean something** and a consistent JSON error shape:

- `422` — invalid input (Pydantic validation failure).
- `401/403` — not authenticated / not authorized.
- `404` — resource not found.
- `429` — rate limited.
- `500` — internal error, with a **generic message + correlation ID** (never a stack trace or
  DB error, which leak schema — see `05` Q8).

The client gets enough to act (and a correlation ID to report); the sensitive detail stays in
the internal log.

---

### Q10. How do streaming responses work, and why use them for LLM answers?

Instead of waiting for the entire answer before responding, the API can **stream tokens as the
LLM generates them** (via a streaming response / server-sent events). The user sees words
appear immediately, which dramatically improves perceived latency on long answers. It pairs
naturally with ASGI's async model. The trade-off: streaming complicates output guardrails
(`05` Q6) — you may need to buffer enough to scan before releasing, or scan post-hoc.

---

### Q11. How do you rate-limit the API, and why does it matter here?

Rate limiting caps how many requests a client can make in a window, enforced in middleware or
a reverse proxy. For this platform it's both a **security control** (DoS / quota-exhaustion
defense — a flood of `/ask` calls could burn the OpenAI budget, `05` STRIDE table) and a
**cost control** (every LLM call costs money). Typically combined with per-user quotas and
request-size caps so one client can't monopolize or bankrupt the service.

---

### Q12. What is middleware and what belongs in it?

Middleware wraps **every** request/response with cross-cutting logic that shouldn't be
duplicated in each route. Good candidates here: request-ID assignment, timing/latency logging,
authentication checks, rate limiting, and log redaction (`05` Q8). The rule: *cross-cutting
concerns go in middleware; business logic stays in services.* This keeps routes thin (Q7) and
ensures, e.g., that audit/timing can't be forgotten on a new endpoint.

---

### Q13. How do you version the API without breaking existing clients?

Introduce versioned paths (`/v1/ask`, `/v2/ask`) or a version header, and keep the old
contract working while clients migrate. This matters in an enterprise setting where downstream
systems (Power BI, internal tools) depend on response shapes — a silent breaking change to
`/ask`'s JSON could break a compliance report. Pydantic response models make the contract
explicit and help detect accidental breakage.

---

### Q14. How is the FastAPI backend tested?

In layers:

- **Unit** — service functions tested directly (retrieval, validation), no HTTP.
- **Integration** — the API tested via FastAPI's `TestClient`, hitting real routes with
  `OFFLINE_MODE` so no external calls are made.
- **Contract** — assert the JSON shape of responses so clients don't silently break (Q13).
- **Invariants** — e.g. `/ask` must never return an answer without sources.

`OFFLINE_MODE` is what makes all of this runnable in CI with no API key (`01` Q13, `11`).

---

### Q15. Why FastAPI over Flask or Django for this platform?

Three fits: **native async** (essential for slow LLM/retrieval I/O without blocking, Q2),
**Pydantic validation built in** (input safety at the boundary, Q5), and **automatic
OpenAPI docs** (the `/docs` interface, valuable for an enterprise API with multiple consumer
teams). Django brings a full ORM/admin stack this service doesn't need; Flask is lighter but
lacks the async-first, validation-first design that an AI API benefits from most.

---

### Q16. How do you handle long-running requests without the client timing out?

An `/ask` that triggers a multi-agent workflow (`04` Q6) can take many seconds — long enough to
hit client/proxy timeouts. Options: **stream** partial results so the connection stays active
and the user sees progress (Q10); or switch to an **async job pattern** — return a job ID
immediately, process in the background, and let the client poll or receive a callback when done.
Streaming suits interactive answers; the job pattern suits heavy workflows (a pharmacovigilance
report) and pairs naturally with human-in-the-loop pauses (`04` Q27).

---

### Q17. What is backpressure and how does the API apply it?

Backpressure is refusing or slowing incoming work when the system is saturated, instead of
accepting everything and collapsing. Here it's enforced by **rate limits, concurrency caps, and
queue limits** (Q11): when the LLM backend or retrieval is at capacity, the API returns `429`
(try again later) rather than piling on requests that will all time out. Without backpressure, a
traffic spike causes a cascading failure — every request slow, everything timing out. Shedding
load gracefully keeps the healthy majority of requests working.

---

### Q18. How should the API behave when a downstream dependency (LLM, DB, vector store) is down?

Fail fast and clearly, not silently or forever. Apply **timeouts** (don't hang waiting on a dead
LLM), **circuit breakers** (stop hammering a failing dependency, return a clear error quickly),
and **graceful degradation** where possible (e.g. `/search` can still return chunks if only the
LLM is down). Critically for this platform, a dependency failure must **never** produce a
fabricated answer — it returns an honest error so the fail-safe property holds end to end (`12`
Q10). The `/health` check surfaces dependency status so orchestration can react.

---

### Q19. Why validate and cap the *size* of requests, not just their shape?

Pydantic validates structure (Q5), but a well-formed request can still be abusive — a
multi-megabyte question, or a batch of thousands of items — exhausting memory or running up LLM
cost. So the API also **caps request size and field lengths**. This is both a DoS defense (`05`
STRIDE) and a cost control (a giant prompt is a giant bill). Size limits at the boundary stop
expensive processing before it starts — cheaper than discovering the problem downstream.

---

### Q20. How do you keep the API's behavior consistent between offline and online modes?

The same routes, request/response shapes, and validation apply in both modes — only the
*implementation* behind the service layer swaps (real LLM/embeddings vs. deterministic
stand-ins, `01` Q13). Because routes are thin and call service functions (Q7), the swap happens
below the API surface, so a client can't tell the difference in contract. This is what makes
`OFFLINE_MODE` useful for testing: the tests exercise the real API paths and contracts, just
with deterministic backends — high confidence that online behavior matches (Q14).

---

### Q21. How do you make the API idempotent for retried requests?

Networks retry, and a naive retry could double a side effect (ingest the same document twice,
`07` Q17). The pattern is an **idempotency key**: the client sends a unique key with the request;
the server records it and, on a repeat with the same key, returns the original result instead of
re-executing. Read-only endpoints (`/search`, `/ask`) are naturally idempotent; the care is for
anything with side effects (`/ingest`, any write tool). Idempotency makes "the client wasn't sure
it got through, so it retried" safe — essential for reliable enterprise integrations.

---

### Q22. What belongs in a request's correlation/trace ID, and why propagate it everywhere?

A correlation ID is a unique token assigned per request and **threaded through every downstream
step** — retrieval, agent nodes, tool calls, the LLM call, the audit log, and the error returned
to the client. It lets you reconstruct one request's entire journey across services from the logs,
which is how you debug "this specific answer was wrong" (`12` Q13) and how the client reports an
issue you can actually find (Q9). Without a propagated correlation ID, logs from concurrent
requests interleave into noise. It's the thread that makes distributed debugging and audit
possible.

---

### Q23. How should the API expose (or not expose) its OpenAPI docs in production?

FastAPI auto-generates interactive docs (`/docs`) — invaluable internally, but in production they
reveal your entire API surface to anyone who reaches them. The posture: keep docs available to
**authenticated internal consumers** (multiple teams depend on them, `08` Q15) but gate or disable
them on public-facing deployments, and never let the docs leak example data containing anything
sensitive. It's the same instinct as not echoing stack traces (`05` Q8) — helpful detail for
insiders shouldn't become reconnaissance for outsiders.

---

### Q24. How do you load-test an AI API meaningfully, given LLM calls dominate latency?

Standard load tests that hammer cheap endpoints miss the point — here the bottleneck is the
**LLM/retrieval backend**, not the web layer. Meaningful load testing uses **realistic query mixes**
(cached vs. uncached, simple vs. multi-agent), measures **p95 under concurrency** including the
real backends (or faithful stand-ins), and probes **backpressure** (does it return `429` gracefully
at saturation, Q17?). The goal is to find where latency and cost curves bend and confirm the
system sheds load rather than collapsing — not to prove the router can serve a trivial response
fast.

---

### Q25. Why separate the ingestion endpoint's concerns from the query endpoints?

`/ingest` is a **privileged, heavy, write** operation; `/ask` and `/search` are **read** operations
on the hot path. Mixing them causes problems: a big ingestion shouldn't starve or slow live
queries, ingestion needs tighter authorization (not everyone may add to the knowledge base, `05`
Q17), and it has different idempotency and failure semantics (`07` Q17). Separating them lets you
scale, secure, and rate-limit each appropriately — and in a larger deployment, run ingestion as a
background job or separate service entirely so corpus updates never degrade answer latency.

---

### Q26. How do you implement graceful shutdown so in-flight requests aren't lost?

When a container is told to stop (deploy, scale-down), it should **stop accepting new requests but
finish in-flight ones** before exiting — otherwise a user's `/ask` is killed mid-answer. ASGI
servers support this via shutdown signals and a drain period: the orchestrator sends the signal,
the app stops taking new work, completes current requests (up to a timeout), then exits. For this
platform it also means flushing any pending audit-log writes (`05` Q7) so no answer goes
un-recorded. Graceful shutdown is what makes rolling/zero-downtime deploys (`11` Q32) actually
seamless rather than dropping whoever was mid-request.

---

### Q27. Where should authentication live — in FastAPI, a gateway, or both?

Often **both**, in layers (defense in depth, `05` Q13). An API **gateway/reverse proxy** can
handle coarse concerns at the edge — TLS termination, basic auth, rate limiting, blocking
malformed traffic — before requests reach the app. FastAPI then enforces **fine-grained**
authorization: resolving the user's role and applying it to RBAC-before-retrieval (`05` Q5), which
only the app understands. The gateway keeps junk out cheaply; the app makes the decisions that need
business context. Putting *all* auth only at the edge misses per-request authorization; putting it
*only* in the app exposes the app to traffic the edge should have dropped.

---

### Q28. How do you keep response times predictable when some queries are far heavier than others?

Query cost here varies wildly — a cached hit is milliseconds, a multi-agent workflow is many
seconds (`04` Q26). Keep latency predictable by **separating fast and slow paths**: serve
cache/simple lookups on the hot path, and route heavy workflows to an **async job pattern** (`08`
Q16) so they don't block or bloat the p95 of simple requests. Set **per-request timeouts** so a
runaway query is bounded (`04` Q8). Report latency **per path/tier** rather than one global number
(`12` Q27), because a single average hides that simple queries are fast and complex ones are slow —
both of which may be fine, as long as each is predictable.

---

### Q29. What belongs in the response schema of `/ask` beyond the answer text?

A regulated answer is more than prose. The response should carry: the **answer text**, the
**citations** (source IDs + versions, `02` Q42), a **grounded/confidence flag** or an explicit
*abstained* status (`06` Q22), a **request/correlation ID** (`08` Q22) for traceability, and
possibly the **retrieved chunk references** for transparency. This structured shape lets
downstream consumers (UI showing citations, audit log, Power BI) use the answer reliably (`09`
Q19), and it encodes the platform's values — an answer without sources or with an abstention flag
is a *first-class* response, not an error. The schema makes "grounded and cited" a contract, not a
hope.

---

### Q30. How do you prevent one misbehaving client from degrading service for everyone (noisy neighbor)?

Per-client **rate limits and quotas** (not just a global limit, `08` Q11), **concurrency caps per
client**, and **fair queuing** so one client's burst can't monopolize the LLM backend and starve
others. Combined with backpressure (`08` Q17), a client exceeding its share gets `429`s while
everyone else stays healthy. Cost attribution per client (`09` Q16) also makes a noisy neighbor
*visible*. In a shared enterprise deployment with multiple teams, isolating clients from each
other's load is what keeps the platform's latency and availability promises credible for the
well-behaved majority.

---

### Q31. How do you design the API so the frontend can show *progress* on a slow agentic answer?

A multi-second agentic run feels broken if the UI just spins. Options: **stream** intermediate
steps or tokens (`08` Q10) so the user sees "retrieving sources… validating… drafting"; or, with
the async job pattern (`08` Q16), expose a **status endpoint** the UI polls for progress ("step 2
of 4"). Surfacing the agent's stage (which you already log, `04` Q28) turns opaque waiting into
visible progress, which matters for the heavier workflows where human review may even be pending
(`04` Q27). The design principle: for anything slow, give the client a way to show *motion*, or it
reads as a hang.

---

### Q32. What's the role of an API gateway in front of this platform, concretely?

A gateway sits at the edge and handles cross-cutting, coarse concerns before traffic reaches
FastAPI: **TLS termination**, **edge rate limiting and request-size caps** (`08` Q19), **coarse
authentication** and blocking obviously-bad traffic, **routing** across service versions (`08`
Q13), and sometimes **response caching** for truly static endpoints. It lets the app focus on
business logic and fine-grained authorization (`08` Q27). The division: gateway = cheap, generic
protection and routing at the perimeter; app = decisions needing business context (RBAC-before-
retrieval, `05` Q5). Both exist because each does what the other can't do well.

---

### Q33. How do you keep the API contract stable while the AI internals change rapidly?

The internals (retrieval strategy, model, agent flow) evolve fast; clients need stability. The
answer is a **well-defined response contract** (`08` Q29) enforced by Pydantic models, with
versioned paths for genuine breaking changes (`08` Q13) and contract tests in CI (`08` Q14). As
long as the *shape* of `/ask`'s response holds — answer, citations, flags, correlation ID — you can
swap hybrid weights, change the model, or restructure the agent underneath without clients
noticing. This decoupling is what lets AI iteration (fast) and enterprise integration (stable)
coexist: the contract is the firewall between internal churn and external dependence.

---

### Q34. How should the API behave differently for an internal service caller vs. an end user?

A human end user and a downstream *service* (Power BI, another system) have different needs.
Humans benefit from streaming (`08` Q31), friendly errors, and conversational shaping; services
want deterministic, complete, structured responses, stable contracts (Q33), idempotency keys (`08`
Q21), and machine-readable errors (`08` Q9). You can serve both from the same core but may expose
them via different endpoints/modes or content negotiation. Recognizing the *caller type* also
affects rate limits and auth (a service account vs. a user token, `05` Q11). One core, two
audiences — don't force a service to parse human-shaped output or a human to consume raw service
payloads.

---

### Q35. What are the observability hooks the API should expose for the rest of the stack?

The API is where requests enter, so it's the natural place to emit: a **correlation ID** per
request propagated downstream (`08` Q22), **structured logs** of route/user/latency/outcome (`05`
Q8), **metrics** (request rate, latency percentiles per path, error rates, `11` Q31), and the
**audit-log trigger** for business events (`08` Q6). These feed the monitoring and tracing that
keep the platform healthy and debuggable (`11` Q30). The API shouldn't *do* the analysis, but it
must *emit* the signals — a request that passes through without leaving an observable trail is one
you can't debug, bill, or audit later.

---

### Q36. How do you handle partial failures where retrieval succeeds but generation fails?

A request can get halfway — chunks retrieved, then the LLM call fails (`12` Q19). The API shouldn't
return a half-answer or a confusing 500. Options: **retry** the generation step (transient
failures), **degrade** by returning the retrieved sources with a clear "couldn't generate an answer,
here's the relevant material" (partial value without fabrication), or return an honest error with a
correlation ID (`08` Q22). What it must never do is **fabricate** to paper over the gap (`08` Q18).
Designing the partial-failure path explicitly — not just the all-success path — is what keeps the
fail-safe property intact when one stage of the pipeline breaks.

---

### Q37. Why return structured citations in the response rather than embedding them in the answer text?

You can do both, but **structured** citations (a separate field listing source IDs/versions, `08`
Q29) are machine-readable: the UI can render clickable sources, the audit log can record them
precisely (`10` Q4), and a validator can check them against retrieved chunks (`09` Q26). Citations
baked only into prose text must be *parsed back out* and are easy for the model to malform. For a
platform where traceability is a hard requirement, structured citations make "every claim is
sourced" a verifiable contract rather than a formatting hope — the answer text can still *show*
them for humans, but the structured field is the authoritative, checkable record.

---

### Q38. How do you prevent the API from leaking internal implementation details through its responses?

Responses and errors should expose the **contract**, not the internals (`08` Q9, Q33). Leaks to
avoid: stack traces and DB errors (reveal schema, `05` Q42), internal service names/paths, model or
infrastructure details an attacker could use for reconnaissance, and verbose debug fields in
production. The response carries what the consumer *needs* (answer, citations, flags, correlation
ID) and nothing about *how* it was produced. This is both security hygiene (don't aid attackers,
`05` Q28) and good API design (clients shouldn't couple to internals they can see). Keep the
window into the system exactly as wide as the contract, no wider.

---

### Q39. What's the right way to handle versioned request/response schemas as the platform matures?

Use **explicit versioning** (`08` Q13) and evolve **additively** where possible: add optional fields
rather than renaming/removing, so existing clients keep working. Reserve a new version (`/v2`) for
genuine breaking changes, support old and new in parallel during migration, and communicate
deprecation timelines. Pydantic models make each version's contract explicit and testable (`08`
Q14). In an enterprise with multiple consumer teams (`08` Q15), a silent breaking change to `/ask`'s
shape could break a compliance report downstream — so schema evolution is itself a change-control
concern (`10` Q18), not a free refactor.

---

### Q40. How do you design the API to make the common case fast and the rare heavy case possible?

Separate the paths by cost (`08` Q28). The **common case** — a cached or simple grounded answer —
takes a fast synchronous path optimized for low latency (streaming, `08` Q10). The **rare heavy
case** — a multi-agent workflow, a bulk operation — takes an **async job path** (`08` Q16) so it
doesn't bloat the common case's latency or hold a connection open for minutes. Report latency per
path (`12` Q27) so the fast path's p95 isn't polluted by the slow path. This is the API embodiment
of tiering by cost/risk (`01` Q18): don't make every request pay for the worst case, and don't force
the heavy case through a path built for speed.

---

### Q41. How do you design health checks that reflect *real* readiness, not just "the process is up"?

A naive health check returns 200 if the web server is running — but the platform isn't *ready* if the
vector store is unreachable or the LLM backend is down (it would accept requests and fail them). A
meaningful **readiness check** verifies critical dependencies are actually reachable before declaring
ready (`08` Q8), so the orchestrator doesn't route traffic to an instance that can't serve. Keep it
distinct from a **liveness check** (is the process alive, or should it be restarted?). The nuance:
readiness checks shouldn't be so heavy they cost real work on every poll, but light enough to catch
"up but can't serve." Getting this right is what makes rolling deploys and auto-restart actually
safe (`11` Q32).

---

### Q42. What's the right way to handle authentication token expiry mid-session for a long workflow?

A multi-minute agentic workflow (`04` Q26) or a human-review pause (`04` Q27) can outlive a
short-lived token (`05` Q11). You don't want the work to fail at the finish line because the token
expired mid-run. Patterns: capture the **authorization context** (the user's identity and scope) into
the run's state at the start so the work proceeds under the established authority, use **refresh
tokens** to renew without re-login, and for human-review pauses, re-authenticate the *reviewer* at
approval time rather than relying on the original requester's token. The principle: authorize the
*action* at initiation, carry that authorization through the workflow, and re-check identity where a
*new human decision* enters (the approval), not continuously.

---

### Q43. How do you keep the API resilient to a slow or misbehaving vector store or database?

A slow dependency shouldn't take the whole API down. Defenses: **timeouts** on every dependency call
(don't wait forever, `08` Q18), **circuit breakers** (stop hammering a failing store, fail fast),
**connection pooling with limits** (don't exhaust the DB), and **graceful degradation** where
possible (`/search` might still work if only the LLM is slow). Combined with backpressure (`08` Q17),
a struggling data tier causes clear, fast errors rather than a cascade of hung requests. The goal is
**fault isolation**: a problem in one dependency produces bounded, honest failures on affected
requests, not a platform-wide outage — and never a fabricated answer to paper over the failure (`08`
Q36).

---

### Q44. Why expose both a "retrieve-only" and an "answer" endpoint, from an API-design view?

Separating `/search` (retrieve only) from `/ask` (retrieve + answer) isn't just internal (`02` Q16) —
it's good API design. It lets consumers choose their layer: a client that wants to build its own
answer UI, inspect what *would* be used, or debug retrieval can call `/search`; one that wants the
finished cited answer calls `/ask`. It also cleanly separates the two cost profiles (retrieval is
cheap, generation is expensive, `01` Q18) and the two failure modes (retrieval vs. generation, `06`
Q3) at the API boundary. Exposing the pipeline's natural seam as an endpoint gives consumers
flexibility and makes the system more debuggable and composable.

---

### Q45. How should the API surface *why* it abstained, not just that it did?

An abstention that just says "I don't know" is less useful than one that explains *why* — so the
response should distinguish: "no relevant sources found" (retrieval gap, maybe the content isn't
ingested, `02` Q51), "found sources but couldn't confidently ground an answer" (low confidence,
`06` Q22), or "this needs human review" (escalation, `04` Q9). Surfacing the *reason* (as a
structured field, `08` Q29) lets the user act appropriately — rephrase, ask an expert, or wait for
review — and lets operators distinguish a coverage gap from over-cautious abstention when tuning
(`02` Q51). A reasoned abstention is a *helpful* non-answer; a bare "I don't know" is a dead end.
Making abstention informative is part of making it a first-class, trustworthy outcome (`06` Q12).

---

### Q46. How do you design the API to support auditability without burdening every endpoint?

Put the audit concern in **shared infrastructure**, not scattered across endpoints. Middleware
assigns the correlation ID and logs request/response metadata (`08` Q12, Q35); the business audit-log
write is a defined step in the agent/service layer (`08` Q6), not re-implemented per route. Routes
stay thin (`08` Q7) and can't *forget* to audit because it's handled centrally. This matters because
auditability is a cross-cutting, mandatory property (`12` Q49) — if each endpoint had to remember to
log correctly, a new endpoint would eventually ship without it. Centralizing it makes "every answer
is audited" a structural guarantee rather than a per-developer discipline that erodes over time.

---

### Q47. What's the right way to expose configuration-driven behavior (like `OFFLINE_MODE`) through the API?

Configuration should change behavior **below the API surface**, not change the contract (`08` Q20).
`OFFLINE_MODE` swaps real backends for stand-ins (`01` Q13), but `/ask`'s request/response shape is
identical either way — a client can't tell. The API shouldn't expose raw config flags to callers or
branch its contract on them; it exposes a stable interface, and config decides *how* that interface
is fulfilled internally. For operational transparency, config *state* might surface in a health/
status endpoint (is this instance in offline mode?) for operators — but the functional contract stays
constant. Config affects implementation, not the promise the API makes to its consumers.

---

### Q48. How do you handle API requests that are valid but semantically nonsensical?

Pydantic validates *structure* (`08` Q5), but a structurally-valid request can be semantically empty
or nonsensical — a blank question, random characters, a question in no supported language. The API
shouldn't crash or waste an expensive LLM call on it. Handling: lightweight **semantic sanity checks**
(reject empty/trivial input early), and downstream, the retrieval relevance threshold naturally
produces an **abstention** for nonsensical queries (nothing relevant is found, `02` Q13). The
response is an honest "I can't answer that" (`08` Q45), not an error or a hallucinated answer.
Catching nonsense early saves cost (`08` Q19); letting the grounding discipline handle the rest means
even a weird-but-valid query fails safe rather than producing noise.

---

### Q49. Why might you separate the "write" (ingestion) API from the "read" (query) API entirely?

Beyond rate-limiting and auth differences (`08` Q25), fully separating them — even into different
services — buys independent **scaling**, **deployment**, and **failure isolation**. Ingestion is
heavy, bursty, and privileged; querying is latency-sensitive and high-volume. Separated, a big
ingestion can't degrade query latency, each scales to its own load pattern (`11` Q49), and a bug in
one can't take down the other. It also cleanly separates their very different security postures
(ingestion can poison the corpus, `05` Q17; querying must enforce RBAC-before-retrieval, `05` Q10).
For a small deployment one service is fine; as load grows, read/write separation is a natural split
that matches how differently the two halves behave.

---

### Q50. What makes an API "boring" in the good sense for this platform?

A boring API is **predictable, stable, and uneventful** — which is exactly what you want fronting a
regulated system (echoing "boring answers are good," `01` Q28). It means: stable contracts that don't
surprise clients (`08` Q33), consistent error shapes (`08` Q9), predictable latency per path (`08`
Q40), honest failures that never fabricate (`08` Q36), and no clever behavior that varies
unexpectedly. Excitement in an API — surprising responses, shifting contracts, creative error
handling — is a liability for the enterprise consumers (Power BI, internal systems) that depend on it
(`08` Q15). The API's job is to be a dependable, well-documented front door; "boring" here means
*trustworthy and unsurprising*, which is a compliment.

---

### Q51. What's the single most important design principle for the API layer?

**Keep routes thin and push all logic into services** (`08` Q7). This one principle generates most
of the API's good properties: testability (service functions tested without HTTP, `08` Q14),
reusability (the same logic serves `/ask`, agents, batch jobs), consistent cross-cutting concerns
(auth, audit, logging in middleware not scattered across routes, `08` Q46), and a stable contract
decoupled from internals (`08` Q33). A route should parse input, call a service, and return —
nothing more. When logic leaks into routes, everything degrades: duplication, untestable handlers,
forgotten audit/security on new endpoints. Thin routes over fat services is the architectural
backbone that keeps the API maintainable, secure, and boring in the good sense (`08` Q50).

---

### Q52. How does the API enforce the platform's safety properties at the boundary?

The API is the first and last line, enforcing safety at the edge. **Inbound**: validate structure
(`08` Q5), cap size (`08` Q19), authenticate and authorize (`08` Q27), reject nonsense early (`08`
Q48). **Outbound**: never return a fabricated answer on failure (`08` Q36), carry citations and
abstention/confidence flags in the response (`08` Q29, Q45), scrub errors of internal detail (`08`
Q42), and emit the audit/observability signals (`08` Q35). The API doesn't *implement* grounding or
RBAC itself — those live deeper — but it's where requests are admitted and answers released, so it
enforces the *boundary* conditions: nothing unauthorized gets in, nothing unsafe or unaudited gets
out. It's the gatekeeper that makes the inner safety guarantees reachable and enforced.

---

### Q53. How do you keep the API resilient to the inherent unpredictability of LLM latency?

LLM calls have highly variable latency (`08` Q2), so the API must not assume fast responses.
Resilience: **async/ASGI** so slow calls don't block other requests (`08` Q2), **timeouts** so a
hung LLM call fails cleanly rather than forever (`08` Q18), **streaming** to improve perceived
latency (`08` Q10), the **async job pattern** for genuinely long workflows (`08` Q16), and
**backpressure** when the LLM backend saturates (`08` Q17). Combined, these let the API stay
responsive and predictable despite an unpredictable dependency — a slow LLM degrades gracefully (a
timeout, a queue) rather than hanging connections or collapsing the service. Designing around the
LLM's latency variance, rather than assuming it away, is central to a reliable AI API.

---

### Q54. What would you monitor at the API layer specifically?

The API is the natural vantage point for request-level signals: **request rate** (traffic, abuse
detection, `05` Q40), **latency percentiles per path** (p50/p95, fast vs. heavy, `08` Q40), **error
rates by type** (4xx client errors vs. 5xx failures), **status distribution** (how often `429`
backpressure fires, `08` Q17), **auth failures** (possible attack, `05` Q23), and **abstention rate**
surfaced through responses (`08` Q45). These feed the platform's overall monitoring (`11` Q31) and
the health dashboard (`12` Q44). The API sees every request's shape and outcome, so it's where you
measure *demand and delivery* — complementing the deeper quality metrics (faithfulness) that live in
the retrieval/generation layers.

---

### Q55. How does the API embody the platform's "boring is good" and "fail safe" values?

The API makes those values concrete at the boundary. **Boring**: stable contracts, consistent error
shapes, predictable latency tiers, no surprising behavior (`08` Q50) — enterprise consumers can
depend on it. **Fail safe**: on any failure it returns an honest error or a safe degradation, never a
fabricated answer (`08` Q36); it fails secure on auth problems (`05` Q32); it abstains informatively
rather than guessing (`08` Q45). The API is where the platform's internal philosophy meets the
outside world, so it must *present* grounding, honesty, and safe failure as the contract — a
well-designed API here is one that's dependable and unsurprising in success and honest and safe in
failure, which is exactly the platform's character (`01` Q28, `12` Q47) expressed at its edge.
