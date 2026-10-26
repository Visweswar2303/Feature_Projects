"""Text-to-SQL generation. Claude when LLM_API_KEY set; otherwise a rule-based builder
covering common count/sum/avg/filter/join questions over the demo schema."""
from __future__ import annotations
import re
import httpx

from .config import settings


def _claude_sql(question: str, schema_text: str, error: str | None = None) -> str | None:
    if not settings.llm_api_key:
        return None
    fix = f"\nThe previous SQL failed with: {error}. Fix it." if error else ""
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages",
                       headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                                "content-type": "application/json"},
                       json={"model": settings.llm_model, "max_tokens": 200,
                             "system": "Generate ONE read-only SQLite SELECT. Output only SQL.",
                             "messages": [{"role": "user", "content": f"Schema:\n{schema_text}\n\nQ: {question}{fix}"}]},
                       timeout=40)
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", [])).strip()
        return re.sub(r"^```sql|^```|```$", "", out, flags=re.M).strip() or None
    except Exception:
        return None


def _rule_sql(question: str) -> str:
    q = question.lower()
    if "how many" in q or "count" in q:
        if "customer" in q:
            return "SELECT COUNT(*) AS n FROM customers"
        return "SELECT COUNT(*) AS n FROM orders"
    if "total" in q or "sum" in q:
        return "SELECT SUM(amount) AS total FROM orders"
    if "average" in q or "avg" in q:
        return "SELECT AVG(amount) AS avg_amount FROM orders"
    if "paid" in q:
        return "SELECT * FROM orders WHERE status = 'paid'"
    if "pending" in q:
        return "SELECT * FROM orders WHERE status = 'pending'"
    if "us" in q and "customer" in q:
        return "SELECT * FROM customers WHERE country = 'US'"
    if "customer" in q:
        return "SELECT * FROM customers"
    return "SELECT * FROM orders LIMIT 10"


def generate_sql(question: str, schema_text: str, error: str | None = None) -> str:
    return _claude_sql(question, schema_text, error) or _rule_sql(question)
