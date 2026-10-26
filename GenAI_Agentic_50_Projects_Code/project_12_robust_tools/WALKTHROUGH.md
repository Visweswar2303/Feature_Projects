# Project 12 — Robust Tools · Deep Walkthrough

> Production-grade tools against a backend that fails ~40% of the time on purpose.
> Pydantic-validated inputs, retry with backoff and a timeout, and errors returned
> **as data** — so the agent recovers instead of the process crashing.

---

## 1. The mental model

In the toy projects, tools always worked. Real tools don't: inputs are malformed,
APIs return 503, calls hang. A robust tool is a **funnel** that turns every one of
those into either a clean result or a *recoverable error string* — never a raised
exception that kills the agent loop.

```
   model's tool_use.input
          │
   ┌──────▼───────┐  bad?  ┌───────────────────────────┐
   │ 1. VALIDATE  ├───────▶│ "ERROR(validation): …"     │ ◀ model fixes the call
   │   (Pydantic) │        └───────────────────────────┘
   └──────┬───────┘
   ┌──────▼───────┐ fails  ┌───────────────────────────┐
   │ 2. RETRY     ├───────▶│ "ERROR(upstream): …"       │ ◀ model retries / tells user
   │  + backoff   │ 3x     └───────────────────────────┘
   │  + timeout   │
   └──────┬───────┘
   ┌──────▼───────┐
   │ 3. SUCCESS   │ "Oslo: 7C, cloudy"
   └──────────────┘
```

The key move: every failure path `return`s a string, and the `tool_result` is
marked `is_error: True`. The model reads it like any other observation and decides
what to do.

---

## 2. Code walkthrough (block by block)

### Validated inputs with Pydantic
```python
class WeatherArgs(BaseModel):
    city: str

    @field_validator("city")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("city must not be blank")
        return v.strip()
```
- The JSON Schema the model sees only says "string". Pydantic enforces the
  *semantics* — non-blank, trimmed. Models hallucinate empty or junk arguments;
  this is your gate.

### The deliberately flaky backend
```python
def _flaky_weather_api(city: str) -> dict:
    roll = random.random()
    if roll < 0.4:
        raise ConnectionError("upstream 503")
    time.sleep(random.choice([0.05, 0.05, 0.4]))
    return {"city": city, "temp_c": random.randint(-5, 35), "cond": "cloudy"}
```
- ~40% of calls raise, and some are slow. This stands in for any real dependency.
  The whole project is about surviving *this*.

### Retry with exponential backoff and a per-call timeout
```python
def _retry(fn, *, attempts=3, base=0.2, timeout=1.0):
    last = None
    for i in range(attempts):
        start = time.time()
        try:
            result = fn()
            if time.time() - start > timeout:
                raise TimeoutError("exceeded per-call timeout")
            return result
        except (ConnectionError, TimeoutError) as e:
            last = e
            time.sleep(base * (2 ** i) + random.uniform(0, 0.1))
    raise last
```
- `base * (2 ** i)` is **exponential backoff** — waits grow 0.2s, 0.4s, 0.8s so a
  struggling upstream isn't hammered.
- `random.uniform(0, 0.1)` is **jitter**, so many clients don't retry in lockstep.
- After `attempts` failures it **re-raises the last error** — retry is bounded,
  not infinite. Only `ConnectionError`/`TimeoutError` are caught; a programming
  bug should still surface.

### The tool: validate → retry → return data or structured error
```python
def tool_get_weather(raw_input: dict) -> str:
    try:
        args = WeatherArgs(**raw_input)
    except ValidationError as e:
        return f"ERROR(validation): {e.errors()[0]['msg']}"

    try:
        data = _retry(lambda: _flaky_weather_api(args.city))
    except Exception as e:
        return f"ERROR(upstream): {e}. You may retry or tell the user it's unavailable."

    return f"{data['city']}: {data['temp_c']}C, {data['cond']}"
```
- Three exits, all **strings**: a validation error (tells the model *what* to fix),
  an upstream error after retries (tells the model it *may retry or give up*), or
  success. Nothing escapes as an exception.
- The error messages are written *for the model* — they're instructions, not just
  diagnostics.

### Marking errors in the loop
```python
results.append({
    "type": "tool_result",
    "tool_use_id": block.id,
    "content": out,
    "is_error": out.startswith("ERROR"),
})
```
- `is_error: True` tells the model this observation was a failure, so it treats it
  as something to recover from rather than a valid reading. The rest of the loop is
  the familiar Project 9 structure, bounded by `MAX_ITERS = 6`.

---

## 3. Running it

```bash
cd project_12_robust_tools
pip install -r requirements.txt

export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)

python main.py
```
`requirements.txt` adds `pydantic>=2.0`. Run the suggested two-city task **several
times** — because the backend fails randomly, no two runs behave identically.

---

## 4. Expected output (illustrative)

> Illustrative only — not a captured run. The backend is random, so your trace
> will differ every time; this shows one plausible path including a recovery.

```
Resilient weather agent. The backend fails ~40% of the time on purpose.
Try: 'What's the weather in Oslo and Cairo? Compare them.'

you > What's the weather in Oslo and Cairo? Compare them.

   get_weather({'city': 'Oslo'}) -> Oslo: 4C, cloudy
   get_weather({'city': 'Cairo'}) -> ERROR(upstream): upstream 503. You may retry or tell the user it's unavailable.
   get_weather({'city': 'Cairo'}) -> Cairo: 29C, cloudy

claude > Oslo is currently about 4C and Cairo about 29C — both cloudy. Cairo is
roughly 25 degrees warmer than Oslo right now.

you > quit
```

### What to notice
- The first `Cairo` call hit the ~40% failure path and returned an
  `ERROR(upstream)` string (also `is_error: True`). The model **read the error and
  retried** on the next turn — exactly the recovery the error message invited.
- The internal `_retry` already tried 3 times before surfacing that error, so a
  surfaced upstream error means *several* real attempts failed.
- No stack trace ever reaches the terminal. If every retry fails, the agent would
  report a clean "unavailable" instead of crashing.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ImportError: pydantic` | dependency missing | `pip install -r requirements.txt` (needs `pydantic>=2`) |
| `ERROR(validation): city must not be blank` | model sent empty/whitespace city | expected — the model should re-call with a real city |
| Agent gives up too early | `attempts` too low for a 40% failure rate | raise `attempts` in `_retry`, or `MAX_ITERS` |
| `[stopped: MAX_ITERS]` | repeated upstream failures exhausted the loop | raise `MAX_ITERS`, or accept the clean failure report |
| Timeout fires on every call | `timeout=1.0` too tight vs. the 0.4s slow path + overhead | raise the `timeout` argument |
| Model treats an error as a valid reading | `is_error` not set on the `tool_result` | keep `"is_error": out.startswith("ERROR")` |

---

## 6. Experiments (make it yours)

1. **Make it fail hard.** Set the failure probability in `_flaky_weather_api` to
   `1.0`. Confirm the agent reports a clean "weather is unavailable" message and
   **never** prints a traceback — the mastery check from the README.
2. **Tune the backoff.** Drop `attempts` to `1` (no retry) and raise the failure
   rate; watch success collapse. Then restore retries and watch it recover —
   feel what backoff buys you.
3. **Add a second validation rule.** Extend `WeatherArgs` to reject cities longer
   than, say, 50 characters, and watch the `ERROR(validation)` message steer the
   model to a cleaner call.

## 7. Mastered when…
You can make the backend fail hard and the agent reports a clean failure instead
of a stack trace — validation, retries, and errors-as-data all doing their job.
Next: **Project 13** turns the loop inward — a *reflection* agent that drafts,
critiques its own work against a rubric, and revises, your first agentic quality
loop.
