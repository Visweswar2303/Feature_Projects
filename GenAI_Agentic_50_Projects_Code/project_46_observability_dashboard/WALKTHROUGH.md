# Project 46 — Observability & cost/latency dashboard · Deep Walkthrough

> Wrap every model call in a **span** that records model, latency, and token
> cost, then aggregate the spans into a dashboard — total cost, p95 latency, and
> cost-by-model — with an alert threshold. The first step toward operating agents
> like real services.

---

## 1. The mental model

In production you cannot ask "what did this agent run cost?" by guessing. You
*measure* it. The standard technique is **tracing**: each unit of work emits a
**span** carrying what happened (which model), how long it took (latency), and
what it consumed (tokens → money). Collect every span from a run and you can
aggregate: total cost, latency percentiles, a breakdown by model, and alerts when
a number crosses a budget.

This project is a self-contained tracer. `Tracer.call(...)` is a drop-in wrapper
around `client.messages.create` that times the call, prices it from a table, and
appends a span. `Tracer.report()` turns the list of spans into the dashboard.

```
   demo_agent (3 steps, each wrapped by tracer.call)
   ┌──────────┐   ┌──────────┐   ┌──────────┐
   │ outline  │   │  draft   │   │ polish   │
   │ (haiku)  │──▶│ (opus)   │──▶│ (opus)   │
   └────┬─────┘   └────┬─────┘   └────┬─────┘
        │ span          │ span         │ span        each span:
        ▼               ▼              ▼             {model, latency, in, out, cost}
   ┌───────────────────────────────────────────┐
   │              tracer.spans (list)            │
   └───────────────────┬─────────────────────────┘
                       ▼  report()
            total cost · total time · p95 latency
            cost by model · ALERT if cost > $0.01
```

---

## 2. Code walkthrough (block by block)

### The price table
```python
# $ per 1M tokens (input, output). Keep in sync with current pricing.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-haiku-5-5": (0.10, 0.50),
}
```
- Cost is computed, not measured — the API returns token *counts*, you supply the
  *rates*. Each entry is `(input_price, output_price)` per **1,000,000** tokens.
  The comment is a warning: a stale table silently reports wrong money. Note the
  opus/haiku spread (haiku input is 40× cheaper) — the whole case for cost
  routing in Project 48.

### The Tracer — a span per call
```python
@dataclass
class Tracer:
    spans: list[dict] = field(default_factory=list)

    def call(self, client, model, system, user, max_tokens=400) -> str:
        t0 = time.time()
        resp = client.messages.create(model=model, max_tokens=max_tokens,
                                       system=system,
                                       messages=[{"role": "user", "content": user}])
        latency = time.time() - t0
        in_tok, out_tok = resp.usage.input_tokens, resp.usage.output_tokens
        pin, pout = PRICES.get(model, (0, 0))
        cost = in_tok / 1e6 * pin + out_tok / 1e6 * pout
        self.spans.append({"model": model, "latency": latency,
                           "in": in_tok, "out": out_tok, "cost": cost})
        return "".join(b.text for b in resp.content if b.type == "text")
```
- **`call` is the instrumentation seam.** Anywhere the agent would call the model
  directly, it calls `tracer.call` instead — so measurement is *impossible to
  forget*. The wrapper does the real request and, transparently, records a span.
- `t0` is captured before the request and `latency` after — wall-clock time for
  that call. `cost` applies the price table to `resp.usage` token counts
  (`/ 1e6` because prices are per million). `PRICES.get(model, (0, 0))` means an
  unpriced model costs `$0` rather than crashing — a gap you'd spot as
  suspiciously free spans.
- The span is a plain dict; in production you'd send this exact payload to
  LangFuse/LangSmith instead of holding it in a list.

### The dashboard — aggregating spans
```python
def report(self):
    if not self.spans:
        print("no spans"); return
    total_cost = sum(s["cost"] for s in self.spans)
    total_lat = sum(s["latency"] for s in self.spans)
    lats = sorted(s["latency"] for s in self.spans)
    p95 = lats[int(len(lats) * 0.95) - 1] if len(lats) > 1 else lats[0]
    print("\n--- OBSERVABILITY DASHBOARD ---")
    print(f"   calls:        {len(self.spans)}")
    print(f"   total cost:   ${total_cost:.5f}")
    print(f"   total time:   {total_lat:.2f}s")
    print(f"   p95 latency:  {p95:.2f}s")
```
- **p95 latency** is the operations metric that matters — not the average, which
  a few fast calls flatter, but the tail your slowest users actually feel. Here:
  sort the latencies, then index at the 95th percentile. The `len > 1` guard
  avoids an out-of-range index on a single span.
- Totals come straight from summing the per-span fields; `.5f` on cost keeps the
  tiny dollar amounts readable.

### Cost by model + the alert
```python
    by_model: dict[str, float] = {}
    for s in self.spans:
        by_model[s["model"]] = by_model.get(s["model"], 0) + s["cost"]
    print("   cost by model:")
    for m, c in by_model.items():
        print(f"     {m}: ${c:.5f}")
    # Alert thresholds — the start of real ops.
    if total_cost > 0.01:
        print("   ALERT: run cost exceeded $0.01 threshold")
```
- **Cost-by-model** attributes spend, so you can see where the money goes — and
  the opus lines will dominate. That attribution is exactly what justifies moving
  cheap work onto haiku.
- The `> 0.01` check is a **budget alert** in miniature. Trivial as code, but it's
  the conceptual leap from "logging numbers" to "ops": a threshold that trips when
  a run misbehaves is how you catch a cost regression before the invoice does.

### The traced agent
```python
def demo_agent(client, tracer, topic) -> str:
    outline  = tracer.call(client, "claude-haiku-5-5", "Give a 3-point outline.", topic)
    draft    = tracer.call(client, "claude-opus-5-5", "Write a short piece from this outline.", outline)
    polished = tracer.call(client, "claude-opus-5-5", "Polish this.", draft)
    return polished
```
- A three-step pipeline where output feeds the next step. The point isn't the
  content — it's that **every step goes through `tracer.call`**, so three spans
  land automatically. One cheap step (haiku) and two strong (opus) give the
  cost-by-model breakdown something to show.

---

## 3. Running it

```bash
cd project_46_observability_dashboard
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py        # runs the 3-step agent, then prints the dashboard
```

---

## 4. Expected output (illustrative)

> Illustrative only — hand-written to show the dashboard's *shape*. No live run
> was made (no API key here). Real token counts, latencies, and costs vary.

```
Instrumented agent run (every call traced for cost + latency).

Code review matters because it catches bugs early, spreads knowledge across the
team, and keeps the codebase consistent. A second pair of eyes finds the edge
cases the author is too close to see, and the review discussion itself teaches
both people. Over time it raises the floor on quality far more cheaply than
chasing defects in production.

--- OBSERVABILITY DASHBOARD ---
   calls:        3
   total cost:   $0.00742
   total time:   4.31s
   p95 latency:  2.10s
   cost by model:
     claude-haiku-5-5: $0.00013
     claude-opus-5-5: $0.00729
   ALERT: run cost exceeded $0.01 threshold

(Ship spans to LangFuse/LangSmith in prod — set their env keys.)
```

### What to notice
- **Cost by model is lopsided**: the single haiku call is a rounding error next to
  the two opus calls. That asymmetry is the motivation for Project 48's cascade —
  push what you can onto the cheap model.
- **p95 ≠ total.** p95 is a per-call tail metric; total time is the sum. Watch p95,
  not the average, when you care about user-felt latency.
- The ALERT line is illustrative — whether it trips depends on the real cost. The
  mechanism (a threshold on `total_cost`) is the lesson, not the exact dollar.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use a `.env` |
| A model's cost shows `$0.00000` | model missing from `PRICES` → `(0,0)` default | add its `(input, output)` rates to the table |
| Reported cost is wrong but non-zero | `PRICES` table is stale vs. current pricing | update the per-1M rates |
| `p95` looks identical to the max | too few spans; `int(n*0.95)-1` lands on the top | fine for small runs — percentiles need volume to be meaningful |
| No ALERT though spend felt high | `total_cost` under the `$0.01` threshold | lower the threshold, or raise it for bigger runs |
| Latencies all ~0 | network cached / mocked, or system clock jitter | run against the live API; `time.time()` measures wall-clock |

---

## 6. Experiments (make it yours)

1. **Add a token budget alert.** Track `sum of in+out tokens` and print an alert
   when it crosses, say, 10k — sometimes you cap tokens, not dollars.
2. **Record `node` names.** Pass a step label into `call` (as Project 50's tracer
   does) and group the dashboard by node, so you see which *step* is expensive,
   not just which model.
3. **Ship to a file.** Append each span as a JSON line to `spans.jsonl`, then load
   it afterward and compute p50/p90/p99 — a first move toward a real trace store.

## 7. Mastered when…
You can answer "what did this run cost and what was its p95 latency?" straight
from your own instrumentation — and you reach for a tracer wrapper by reflex
rather than calling the model raw. Next: **Project 47** wraps the agent in safety
guardrails — input scanning, untrusted context, and PII redaction.
