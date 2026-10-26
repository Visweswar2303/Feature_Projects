"""
Project 4 — Structured output: prompt -> validated JSON (Pydantic).

The single most important skill for agents: getting data your code can TRUST.
We force the model to return JSON matching a Pydantic schema, validate it, and
retry with the error fed back on failure — bounded so it can't loop forever.

This uses the Messages API structured-outputs feature (output_config.format),
which constrains the response to your JSON schema.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import os
import sys

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

MODEL = "claude-opus-5-5"
MAX_RETRIES = 3


# ── The schema we want back ───────────────────────────────────────────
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


SAMPLE_TEXT = """
ACME Corp  —  Invoice #INV-2041
  2 x Widget deluxe  @ 19.99
  5 x Cable (1m)     @  3.50
  1 x Setup fee      @ 50.00
Total due: USD 139.98
"""


def extract_invoice(client: anthropic.Anthropic, raw_text: str) -> Invoice:
    """Extract a validated Invoice, retrying on invalid JSON up to MAX_RETRIES."""
    # Pydantic gives us the exact JSON schema to constrain the model with.
    schema = Invoice.model_json_schema()

    messages = [
        {
            "role": "user",
            "content": (
                "Extract the invoice as JSON matching the given schema.\n\n"
                f"INVOICE TEXT:\n{raw_text}"
            ),
        }
    ]

    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            messages=messages,
            # Structured outputs: constrain the response to our JSON schema.
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": schema,
                }
            },
        )
        raw_json = "".join(b.text for b in response.content if b.type == "text")

        try:
            # Validate against Pydantic. This is the line that makes the data
            # trustworthy — never skip it, even with structured outputs on.
            return Invoice.model_validate_json(raw_json)
        except ValidationError as e:
            last_error = e
            print(f"   [attempt {attempt} invalid: {e.error_count()} error(s), retrying]")
            # Feed the model its own output + the validation error so it can fix it.
            messages.append({"role": "assistant", "content": raw_json})
            messages.append(
                {
                    "role": "user",
                    "content": f"That failed validation:\n{e}\nReturn corrected JSON only.",
                }
            )

    raise RuntimeError(f"Could not get valid output after {MAX_RETRIES} tries: {last_error}")


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic()
    print("Extracting a structured invoice from messy text...\n")

    invoice = extract_invoice(client, SAMPLE_TEXT)

    # `invoice` is now a typed object — autocomplete, type safety, the works.
    print(f"Vendor:   {invoice.vendor}")
    print(f"Number:   {invoice.invoice_number}")
    print(f"Total:    {invoice.total} {invoice.currency}")
    print("Items:")
    for item in invoice.line_items:
        print(f"  - {item.quantity} x {item.description} @ {item.unit_price}")

    # Prove it's real structured data, not a string:
    computed = sum(i.quantity * i.unit_price for i in invoice.line_items)
    print(f"\nComputed from line items: {computed:.2f}  (stated total {invoice.total})")


if __name__ == "__main__":
    main()
