# Project 4 — Structured Output: Prompt → Validated JSON · Deep Walkthrough

> The single most important skill for agents: getting data your code can
> **trust**. Force the model to return JSON matching a Pydantic schema, validate
> it, and retry with the error fed back on failure — bounded so it can't loop
> forever.

---

## 1. The mental model

Free-form text is for humans; your *code* needs typed fields it can index,
compute on, and pass to other systems. Project 4 turns a messy invoice blob into
a typed `Invoice` object in three guarded steps:

```
   Pydantic model ──▶ .model_json_schema() ──┐
                                              ▼
   raw text ──▶ create(output_config.format = json_schema) ──▶ JSON string
                                              │
                   model_validate_json(...)   ▼
                            ├─ OK   ──▶ typed Invoice  ✓
                            └─ ValidationError ──▶ feed error back, retry
                                                     (up to MAX_RETRIES)
```

Two ideas do the work:
1. **Structured outputs** (`output_config.format`) *constrain* the model's output
   to your JSON schema at generation time.
2. **Validation is still mandatory.** Constrained generation reduces bad output;
   `model_validate_json` is what actually makes it *trustworthy*. The bounded
   retry loop feeds any validation error back so the model can self-correct.

---

## 2. Code walkthrough (block by block)

### Config
```python
MODEL = "claude-opus-5-5"
MAX_RETRIES = 3
```
- `MAX_RETRIES` bounds the self-correction loop so a model that keeps producing
  invalid data can't spin forever — it fails loudly instead.

### The schema — Pydantic models
```python
class LineItem(BaseModel):
    description: str
    quantity: int
    unit_price: float


class Invoice(BaseModel):
    vendor: str = Field(description="Company that issued the invoice")
    invoice_number: str
    total: float = Field(description="Grand total amount")
    currency: str = Field(description="3-letter code, e.g. USD")
    line_items: list[LineItem]
```
- The Pydantic models are the **single source of truth** for the shape you want.
  `Invoice` nests a list of `LineItem`, so the schema is recursive — the model
  must return structured line items, not a flattened string.
- `Field(description=...)` is not decoration: those descriptions travel into the
  generated JSON schema and give the model guidance (e.g. "3-letter code, e.g.
  USD") on how to fill each field.

### The input text
```python
SAMPLE_TEXT = """
ACME Corp  —  Invoice #INV-2041
  2 x Widget deluxe  @ 19.99
  5 x Cable (1m)     @  3.50
  1 x Setup fee      @ 50.00
Total due: USD 139.98
"""
```
- Deliberately messy (dashes, ragged spacing, prose) — the kind of real input
  you can't parse with a regex but the model can.

### Building the schema and the first message
```python
def extract_invoice(client, raw_text) -> Invoice:
    schema = Invoice.model_json_schema()

    messages = [
        {"role": "user",
         "content": ("Extract the invoice as JSON matching the given schema.\n\n"
                     f"INVOICE TEXT:\n{raw_text}")},
    ]
```
- `Invoice.model_json_schema()` generates the JSON Schema straight from the
  Pydantic model — no hand-written schema to drift out of sync with the class.
- `messages` is mutable: the retry loop will **append** to it so each retry sees
  the full history (the bad output and the error).

### The retry loop — the constrained call
```python
    for attempt in range(1, MAX_RETRIES + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            messages=messages,
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": schema,
                }
            },
        )
        raw_json = "".join(b.text for b in response.content if b.type == "text")
```

| Field | What it does |
|-------|--------------|
| `output_config.format.type` | `"json_schema"` — switch on structured outputs |
| `output_config.format.schema` | the schema from `model_json_schema()`; constrains generation to this shape |
| `messages` | grows each retry with the prior bad JSON + the error |

- The response text is still a **list of content blocks** (Project 1's lesson) —
  join the `text` blocks to get the JSON string.

### Validation — the line that makes data trustworthy
```python
        try:
            return Invoice.model_validate_json(raw_json)
        except ValidationError as e:
            last_error = e
            print(f"   [attempt {attempt} invalid: {e.error_count()} error(s), retrying]")
            messages.append({"role": "assistant", "content": raw_json})
            messages.append(
                {"role": "user",
                 "content": f"That failed validation:\n{e}\nReturn corrected JSON only."}
            )
```
- `model_validate_json` parses **and** type-checks against the Pydantic model. On
  success you get a typed `Invoice` back and return immediately. **Never skip
  this even with structured outputs on** — constrained generation is not a
  guarantee of semantic correctness (wrong types, missing values still happen).
- On failure, the model's own bad output is appended as an `assistant` turn and
  the validation error as a `user` turn — so the next attempt literally sees
  *what it got wrong* and can fix it. This is the self-correction pattern that
  underlies reliable tool use.

### Giving up cleanly
```python
    raise RuntimeError(f"Could not get valid output after {MAX_RETRIES} tries: {last_error}")
```
- If all retries fail, raise — don't return half-valid data. A bounded failure is
  better than a silent bad object flowing downstream.

### Proving it's real data
```python
    computed = sum(i.quantity * i.unit_price for i in invoice.line_items)
    print(f"\nComputed from line items: {computed:.2f}  (stated total {invoice.total})")
```
- The payoff: `invoice.line_items` are real typed objects, so you can do
  arithmetic on them and cross-check the stated total — something impossible with
  a raw string.

---

## 3. Running it

```bash
cd project_04_structured_output
pip install -r requirements.txt

# provide your key — either:
export ANTHROPIC_API_KEY=sk-ant-...        # Git Bash / macOS / Linux
#   setx ANTHROPIC_API_KEY sk-ant-...      # Windows (new terminal after)
# or copy ../.env.example to .env and edit it

python main.py
```

This one is a **single-shot script**, not a REPL — it extracts the built-in
`SAMPLE_TEXT` and prints the parsed invoice, then exits.

---

## 4. Expected output (illustrative)

> Illustrative only — not a live run. Values come from `SAMPLE_TEXT`; on a clean
> run no retry lines appear.

```
Extracting a structured invoice from messy text...

Vendor:   ACME Corp
Number:   INV-2041
Total:    139.98 USD
Items:
  - 2 x Widget deluxe @ 19.99
  - 5 x Cable (1m) @ 3.5
  - 1 x Setup fee @ 50.0

Computed from line items: 139.98  (stated total 139.98)
```

If a retry were triggered (e.g. a required field missing from the text), you'd
first see a line like:

```
   [attempt 1 invalid: 1 error(s), retrying]
```

### What to notice
- The output is built from **typed attributes** (`invoice.vendor`,
  `item.unit_price`), not string slicing — that's the whole point.
- `Computed from line items` matches the `stated total` because the extracted
  numbers are real floats you can sum. A mismatch would flag a bad extraction.
- A clean extraction shows **no** `[attempt N invalid...]` lines; those only
  appear when `model_validate_json` rejected the JSON and the loop retried.

---

## 5. Common errors & fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR: set ANTHROPIC_API_KEY` | key not in env | export it, or use `.env` |
| `RuntimeError: Could not get valid output after 3 tries` | text truly lacks a required field, or schema too strict | relax the schema / make the field optional, or raise `MAX_RETRIES` |
| `TypeError`/unknown kwarg on `output_config` | SDK too old for structured outputs | upgrade `anthropic` (`pip install -U -r requirements.txt`) |
| `ValidationError` on every attempt | field types don't match reality (e.g. `total` arrives as a string) | adjust the Pydantic types or add `Field` descriptions to guide the model |
| JSON looks right but `model_validate_json` fails | extra prose around the JSON | the retry prompt says "Return corrected JSON only" — keep that instruction |
| Output truncated / invalid JSON | reply hit `max_tokens` | raise `max_tokens` for large invoices |

---

## 6. Experiments (make it yours)

1. Mangle `SAMPLE_TEXT` — remove the total line, add noise or a stray currency
   symbol — and confirm it still extracts the line items correctly.
2. Add a **required** field the text can't supply (e.g. `due_date: str`) and watch
   the `[attempt N invalid...]` retry loop fire, then fail at `MAX_RETRIES`. Then
   make it `due_date: str | None = None` and watch it pass.
3. Set `MAX_RETRIES = 1` and give it genuinely broken input — observe how a tight
   bound makes the failure fast and explicit instead of expensive.

## 7. Mastered when…
You reliably get a **validated typed object** back and the failure path is
**bounded** — and you can explain why validation is still required even with
structured outputs on. This is the backbone of tool calling (Project 8) and every
agent after it. Next: **Project 5** turns prompting itself into something
measurable — zero-shot vs few-shot vs chain-of-thought, scored by accuracy and
token cost.
