# API-Orchestration Agent — Research Notes

> Project #23 · Category: Tool & Environment Use
> Companion to `README.md`, `app/agent.py`, `app/eval.py`.

## 1. Problem statement
Many tasks span several services ("find the record, get its details, act on the latest"). The agent
must **plan a call sequence**, **thread** each response into the next request, and keep real side
effects safe (no duplicate writes, graceful handling of rate limits / transient errors).

## 2. Method — plan → thread → execute (with safety)
1. **Plan** (`_plan_chain`): the request becomes an ordered list of `{method, url, write}` calls.
   Deterministic demo uses a public echo API (`httpbin`) so threading is observable live; real mode
   uses the LLM to pick endpoints.
2. **Thread**: a value extracted from call *N*'s JSON response (`uuid`/`url`/text) is substituted into
   call *N+1*'s URL template (`{prev}`). `trace.context` records the threaded chain.
3. **Execute with resilience**: `_fetch_with_backoff` retries transient failures (timeouts/5xx) with
   bounded exponential backoff; non-transient errors stop immediately.
4. **Idempotency**: write calls get a deterministic `idempotency_key = H(method,url,payload)` so a
   retried write cannot create a duplicate side effect.

### 2.1 Safety argument
Writes are the only dangerous calls; the idempotency key makes retries of a write safe (the server
can dedupe), and backoff respects rate limits rather than hammering. Reads are bounded by the fetch
tool's size cap.

## 3. Implementation
`app/agent.py::run_orchestrator(task, max_steps) -> Trace`. Each `ApiCall` records method, (threaded)
URL, idempotency key, status, attempts, and latency. Real HTTP runs when the network is available;
offline it records the planned chain and stops with `no-network`.

## 4. Evaluation
Network-free logic vs optional live chain:

| Metric | Network? | Meaning |
|---|---|---|
| `idempotency_stable` | no | identical write inputs → identical key; different → different |
| `threading_ok` | no | a value flows from one call into the next |
| `backoff_bounded` | no | attempts ≤ retries+1 (no unbounded retry) |
| `live_chain_ok` | yes | a real 2-call chain completed (None offline) |

`logic_pass` must hold everywhere.

## 5. Results (fill in)
| Mode | idempotency | threading | backoff | live |
|---|---|---|---|---|
| offline | ✓ | ✓ | ✓ | None |
| online + key | ✓ | ✓ | ✓ | ✓ |

## 6. Limitations
- Uses `web_fetch` (GET-oriented) as the HTTP primitive; true POST/PUT/DELETE bodies + auth headers
  would extend the tool (the design README covers OpenAPI-driven typed calls).
- Idempotency is client-side bookkeeping; real dedupe requires server support for the key.
- Response threading extracts a few common fields; a schema-aware extractor (or `run_python`) handles
  arbitrary shapes.

## 7. References
- Saga pattern / compensating transactions (multi-write orchestration).
- Idempotency keys (Stripe-style) for safe retries.
- Exponential backoff with jitter (rate-limit etiquette).
- Related: **#02** tool-calling loop, **#03** tool router (huge specs), **#07** recovery, **#39** HITL for writes.
