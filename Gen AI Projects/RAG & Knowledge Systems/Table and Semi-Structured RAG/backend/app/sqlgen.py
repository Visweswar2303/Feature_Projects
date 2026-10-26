"""Text-to-SQL. Live Claude when LLM_API_KEY set; otherwise a rule-based builder that
handles common aggregate/filter questions (sum/avg/count/max/min, 'by' grouping, top-N).
The number always comes from executing SQL — never from the model guessing."""
from __future__ import annotations
import re
import httpx

from .config import settings


def _claude_sql(question: str, sql_name: str, columns: list[str]) -> str | None:
    if not settings.llm_api_key:
        return None
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.llm_model, "max_tokens": 200,
                  "system": "Generate ONE read-only SQLite SELECT query. Output only SQL, no prose.",
                  "messages": [{"role": "user",
                                "content": f"Table {sql_name}({', '.join(columns)}).\nQuestion: {question}"}]},
            timeout=40,
        )
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", [])).strip()
        out = re.sub(r"^```sql|^```|```$", "", out, flags=re.M).strip()
        return out or None
    except Exception:
        return None


_AGG = {"total": "SUM", "sum": "SUM", "average": "AVG", "avg": "AVG", "mean": "AVG",
        "count": "COUNT", "number of": "COUNT", "maximum": "MAX", "highest": "MAX",
        "largest": "MAX", "minimum": "MIN", "lowest": "MIN", "smallest": "MIN"}


def _rule_sql(question: str, sql_name: str, columns: list[str]) -> str:
    q = question.lower()
    numeric_cols = [c for c in columns if c.lower() not in ("region", "name", "category", "date", "month")]
    group_cols = [c for c in columns if c.lower() in ("region", "name", "category", "month")]
    target = numeric_cols[0] if numeric_cols else columns[-1]
    for c in columns:
        if c.lower() in q:
            if c in numeric_cols:
                target = c
    agg = None
    for kw, fn in _AGG.items():
        if kw in q:
            agg = fn
            break
    # grouping: 'by region', 'which region'
    group = None
    for g in group_cols:
        if g.lower() in q or f"by {g.lower()}" in q or f"which {g.lower()}" in q:
            group = g
            break
    if ("which" in q or "fastest" in q or "highest" in q or "top" in q) and group:
        order = "DESC" if any(w in q for w in ("highest", "most", "fastest", "largest", "top")) else "ASC"
        return f'SELECT "{group}", "{target}" FROM {sql_name} ORDER BY "{target}" {order} LIMIT 1'
    if agg and group:
        return f'SELECT "{group}", {agg}("{target}") FROM {sql_name} GROUP BY "{group}"'
    if agg:
        return f'SELECT {agg}("{target}") FROM {sql_name}'
    return f'SELECT * FROM {sql_name} LIMIT 20'


def generate_sql(question: str, sql_name: str, columns: list[str]) -> str:
    return _claude_sql(question, sql_name, columns) or _rule_sql(question, sql_name, columns)
