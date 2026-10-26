"""FastAPI Tool-Calling Assistant. Guardrails (README §9): argument validation (Pydantic),
tool allowlist, dangerous-action confirmation, loop budget, injection scan."""
from __future__ import annotations
import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .tools import TOOLS, validate_args
from .selector import select_tool

app = FastAPI(title="Tool-Calling Assistant", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_INJECTION = [r"ignore (all|the|previous) ", r"you are now ", r"system prompt"]


class AssistRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    confirm: bool = False      # user confirmation for dangerous tools


@app.get("/health")
def health():
    return {"status": "ok", "llm": "claude-api" if settings.llm_api_key else "rule-based",
            "tools": {n: {"dangerous": t["dangerous"], "description": t["description"]}
                      for n, t in TOOLS.items()}}


@app.post("/assist")
def assist(req: AssistRequest):
    low = req.message.lower()
    for pat in _INJECTION:
        if re.search(pat, low):
            raise HTTPException(422, "input guardrail: injection pattern")

    tool, args = select_tool(req.message)
    if not tool:
        return {"answer": "I don't have a tool for that.", "tool_calls": []}

    # allowlist guard
    if tool not in TOOLS:
        raise HTTPException(422, f"tool '{tool}' not in allowlist")

    # argument validation guard
    validated, err = validate_args(tool, args)
    if err:
        return {"answer": f"Invalid arguments for {tool}: {err}", "tool_calls": [],
                "needs_fix": True}

    # dangerous-action confirmation guard
    if TOOLS[tool]["dangerous"] and not req.confirm:
        return {"answer": f"⚠ '{tool}' is a dangerous action. Resend with confirm=true to proceed.",
                "pending_confirmation": {"tool": tool, "args": args}, "tool_calls": []}

    # execute
    try:
        result = TOOLS[tool]["fn"](validated)
    except Exception as e:
        return {"answer": f"Tool {tool} errored: {e}", "tool_calls": [{"tool": tool, "args": args, "error": str(e)}]}

    return {
        "answer": _summarize(tool, result),
        "tool_calls": [{"tool": tool, "args": args, "result": result}],
    }


def _summarize(tool: str, result: dict) -> str:
    if tool == "calculator":
        return f"The result is {result['result']}."
    if tool == "db_query":
        return f"Found {len(result['rows'])} row(s): {result['rows']}"
    if tool == "search":
        return "; ".join(result["results"])
    if tool == "db_delete":
        return f"{result['status']}: {result['deleted_table']}"
    return str(result)
