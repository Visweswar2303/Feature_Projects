"""Function-Calling Agent — research-grade, faithful implementation.

Implements a native tool-calling agent loop over the OpenAI function-calling API
(Schick et al., Toolformer, 2023; OpenAI function calling, 2023). Unlike ReAct
(#01) which parses tools out of free text, this uses the model's STRUCTURED
tool-call protocol: the model returns typed `tool_calls`, the runtime validates
each against its JSON Schema, executes (supporting parallel independent calls),
threads `tool` results back, and loops until the model answers with no calls.

Research-grade elements: JSON-Schema argument validation BEFORE execution,
parallel-call handling, per-tool error capture (errors become tool results the
model can self-correct from), a round budget, oscillation detection, and a full
structured trace with token accounting.

Offline mock mode drives a deterministic 1-call trajectory; real with a key.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from typing import Any

from .llm import LLMClient
from . import tools as T

AGENT_NAME = "Function-Calling Agent"
AGENT_DESC = "Native tool-calling loop with JSON-Schema arg validation, parallel calls, and budgets."

_llm = LLMClient()

TOOL_NAMES = ["calculator", "run_python", "web_search", "web_fetch"]

SYSTEM_PROMPT = (
    "You are a function-calling assistant. Call the provided functions as needed "
    "to answer the user, then give a final natural-language answer with no further "
    "calls. Base your answer only on tool results you received."
)


# --- lightweight JSON-Schema validation ------------------------------------
def validate_args(args: dict, schema: dict) -> tuple[bool, str]:
    """Validate tool-call arguments against a (subset of) JSON Schema:
    required keys present, declared types match. Returns (ok, message)."""
    params = schema.get("parameters", {}) or {}
    props = params.get("properties", {}) or {}
    required = params.get("required", []) or []
    for r in required:
        if r not in args:
            return False, f"missing required argument '{r}'"
    type_map = {"string": str, "number": (int, float), "integer": int,
                "boolean": bool, "object": dict, "array": list}
    for k, v in args.items():
        if k in props and "type" in props[k]:
            exp = type_map.get(props[k]["type"])
            if exp and not isinstance(v, exp):
                # tolerate ints where number expected etc.; only hard-fail clear mismatches
                if not (props[k]["type"] == "number" and isinstance(v, (int, float))):
                    return False, f"argument '{k}' expected {props[k]['type']}, got {type(v).__name__}"
    return True, "ok"


@dataclass
class ToolCallRecord:
    round: int
    name: str
    args: dict
    valid: bool
    validation_msg: str
    result: str | None = None
    error: bool = False


@dataclass
class Trace:
    task: str
    rounds: int = 0
    calls: list[ToolCallRecord] = field(default_factory=list)
    answer: str | None = None
    stopped_reason: str = ""
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    llm_mode: str = "mock"


def run_function_calling(task: str, max_steps: int = 8,
                         tools: list[str] | None = None) -> Trace:
    tool_names = tools or TOOL_NAMES
    specs = T.specs_for(tool_names)
    registry = T.registry_for(tool_names)
    spec_by_name = {s["function"]["name"]: s["function"] for s in specs}

    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": task}]
    trace = Trace(task=task, llm_mode=_llm.mode)
    recent = []

    for r in range(max_steps):
        trace.rounds = r + 1
        res = _llm.complete_with_tools(messages, specs)
        trace.total_prompt_tokens += res.prompt_tokens
        trace.total_completion_tokens += res.completion_tokens

        if not res.tool_calls:
            trace.answer = res.text or "(no content)"
            trace.stopped_reason = "answered"
            break

        # oscillation guard: same multiset of (name,args) repeated
        sig = tuple(sorted((c["name"], json.dumps(c["arguments"], sort_keys=True))
                           for c in res.tool_calls))
        recent.append(sig)
        if recent.count(sig) >= 3:
            trace.answer = "Stopped: tool-call oscillation."
            trace.stopped_reason = "oscillation"
            break

        messages.append({
            "role": "assistant", "content": res.text or None,
            "tool_calls": [{"id": c["id"], "type": "function",
                            "function": {"name": c["name"],
                                         "arguments": json.dumps(c["arguments"])}}
                           for c in res.tool_calls],
        })

        # execute each call (independent calls could be parallelized; order is
        # irrelevant for correctness here since each is appended by id)
        for c in res.tool_calls:
            name, args = c["name"], c["arguments"]
            schema = spec_by_name.get(name)
            if schema is None:
                rec = ToolCallRecord(r, name, args, False, "unknown tool", error=True)
                out = f"error: unknown tool '{name}'"
            else:
                ok, msg = validate_args(args, schema)
                if not ok:
                    rec = ToolCallRecord(r, name, args, False, msg, error=True)
                    out = f"error: invalid arguments ({msg})"
                else:
                    try:
                        out = str(registry[name](**args))
                        rec = ToolCallRecord(r, name, args, True, "ok", result=out[:300],
                                             error=out.startswith("error"))
                    except Exception as e:
                        out = f"error: {e}"
                        rec = ToolCallRecord(r, name, args, True, "ok", result=out[:300], error=True)
            trace.calls.append(rec)
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    else:
        trace.answer = trace.answer or "Stopped: round budget exhausted."
        trace.stopped_reason = trace.stopped_reason or "max_rounds"

    return trace


def run_agent(user_input: str, max_steps: int = 8) -> dict:
    tr = run_function_calling(user_input, max_steps=max_steps)
    return {
        "answer": tr.answer,
        "steps": [asdict(c) for c in tr.calls],
        "rounds": tr.rounds,
        "stopped_reason": tr.stopped_reason,
        "tokens": {"prompt": tr.total_prompt_tokens, "completion": tr.total_completion_tokens},
        "llm_mode": tr.llm_mode,
    }
