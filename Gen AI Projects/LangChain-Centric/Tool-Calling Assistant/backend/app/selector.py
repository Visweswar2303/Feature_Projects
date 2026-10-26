"""Tool selection: Claude tool-calling when LLM_API_KEY set; otherwise a rule-based
selector so the assistant runs offline. Returns (tool_name, args) or (None, None)."""
from __future__ import annotations
import re
import json
import httpx

from .config import settings
from .tools import TOOLS


def _rule_select(message: str):
    m = message.lower()
    # arithmetic
    expr = re.search(r"[-+]?\d[\d\s+\-*/().]*[\d)]", message)
    if any(w in m for w in ("calculate", "what is", "+", "-", "*", "/", "sum", "times")) and expr:
        return "calculator", {"expression": expr.group(0).strip()}
    if "delete" in m or "drop" in m:
        table = next((t for t in ("orders", "customers") if t in m), "orders")
        return "db_delete", {"table": table}
    if any(w in m for w in ("show", "list", "rows", "orders", "customers", "query")):
        table = next((t for t in ("orders", "customers") if t in m), "orders")
        return "db_query", {"table": table, "limit": 10}
    if any(w in m for w in ("search", "find", "look up", "latest")):
        return "search", {"query": message}
    return None, None


def _llm_select(message: str):
    if not settings.llm_api_key:
        return None, None
    tool_list = "\n".join(f"- {n}({list(t['schema'].model_fields)}): {t['description']}"
                          for n, t in TOOLS.items())
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.llm_model, "max_tokens": 200,
                  "system": f"Choose ONE tool and its args as JSON {{\"tool\":..,\"args\":{{..}}}}.\nTools:\n{tool_list}",
                  "messages": [{"role": "user", "content": message}]},
            timeout=40,
        )
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", []))
        obj = json.loads(re.search(r"\{.*\}", out, re.S).group(0))
        return obj.get("tool"), obj.get("args", {})
    except Exception:
        return None, None


def select_tool(message: str):
    tool, args = _llm_select(message)
    if tool in TOOLS:
        return tool, args or {}
    return _rule_select(message)
