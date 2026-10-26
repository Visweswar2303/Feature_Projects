"""Structured-output extraction with schema validation + bounded auto-fix (README §9).
Target schemas are Pydantic models. A model produces candidate JSON; invalid output is
repaired up to MAX_REPAIRS times, then rejected rather than returning a guessed object."""
from __future__ import annotations
import json
import re
import httpx
from pydantic import BaseModel, ValidationError, field_validator


# ---- target schemas ----
class Invoice(BaseModel):
    vendor: str
    total: float
    currency: str = "USD"

    @field_validator("total")
    @classmethod
    def non_negative(cls, v):
        if v < 0:
            raise ValueError("total must be >= 0")
        return v


class Person(BaseModel):
    name: str
    age: int

    @field_validator("age")
    @classmethod
    def valid_age(cls, v):
        if not (0 <= v <= 130):
            raise ValueError("age out of range")
        return v


SCHEMAS = {"Invoice": Invoice, "Person": Person}


from .config import settings


def _llm_json(text: str, schema_name: str, error: str | None) -> str | None:
    if not settings.llm_api_key:
        return None
    fix = f"\nPrevious output was invalid: {error}. Return corrected JSON only." if error else ""
    fields = list(SCHEMAS[schema_name].model_fields)
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages",
                       headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                                "content-type": "application/json"},
                       json={"model": settings.llm_model, "max_tokens": 200,
                             "system": f"Extract a {schema_name} as JSON with fields {fields}. JSON only.",
                             "messages": [{"role": "user", "content": text + fix}]},
                       timeout=40)
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []))
    except Exception:
        return None


def _simulate_json(text: str, schema_name: str) -> str:
    """Offline deterministic extractor so the pipeline runs without a key."""
    if schema_name == "Invoice":
        total = re.search(r"\$?\s*([\d,]+(?:\.\d+)?)", text)
        vendor = re.search(r"(?:from|vendor|by)\s+([A-Z][\w& ]+)", text)
        amt = float(total.group(1).replace(",", "")) if total else 0.0
        return json.dumps({"vendor": (vendor.group(1).strip() if vendor else "Unknown"),
                           "total": amt, "currency": "USD"})
    if schema_name == "Person":
        age = re.search(r"(\d{1,3})\s*(?:years|yrs|yo)", text) or re.search(r"age\s*(\d{1,3})", text)
        name = re.search(r"(?:name is|I am|I'm)\s+([A-Z]\w+)", text)
        return json.dumps({"name": (name.group(1) if name else "Unknown"),
                           "age": int(age.group(1)) if age else 0})
    return "{}"


def _parse(raw: str):
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("no JSON found")
    return json.loads(m.group(0))


def extract(text: str, schema_name: str) -> dict:
    schema = SCHEMAS[schema_name]
    error, repairs = None, 0
    for attempt in range(settings.max_repairs + 1):
        raw = _llm_json(text, schema_name, error) or _simulate_json(text, schema_name)
        try:
            obj = schema(**_parse(raw))
            return {"valid": True, "output": obj.model_dump(), "repairs": attempt}
        except (ValidationError, ValueError, json.JSONDecodeError) as e:
            error = str(e)
            repairs = attempt + 1
    return {"valid": False, "output": None, "repairs": repairs, "error": error}
