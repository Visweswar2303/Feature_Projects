"""
Project 9 — Hand-built ReAct agent (multi-tool, no framework).

Extends Project 8 from one tool to several, and lets the model CHOOSE and CHAIN
them across iterations until the task is done. You own the whole loop — this is
the reference you'll compare every framework against in Project 10.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import ast
import datetime as dt
import operator
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

MODEL = "claude-opus-5-5"
MAX_ITERS = 8

# A scratch directory the file tool is allowed to read from (safety boundary).
SCRATCH = Path(__file__).parent / "scratch"
SCRATCH.mkdir(exist_ok=True)
# A DevOps-themed scratch file: per-service incident counts.
(SCRATCH / "incident_counts.txt").write_text(
    "orders-service 10\n"
    "api-gateway 20\n"
    "payments-service 30\n"
    "auth-service 40\n",
    encoding="utf-8",
)

# ── Tool implementations ──────────────────────────────────────────────
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def _calc(expr: str):
    def ev(n):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.BinOp):
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp):
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported")
    return ev(ast.parse(expr, mode="eval").body)


def tool_calculator(expression: str) -> str:
    try:
        return str(_calc(expression))
    except Exception as e:
        return f"ERROR: {e}"


def tool_current_time(_: dict | None = None) -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def tool_read_file(filename: str) -> str:
    # Only allow reading inside the scratch dir — never arbitrary paths.
    target = (SCRATCH / filename).resolve()
    if SCRATCH.resolve() not in target.parents and target != SCRATCH.resolve():
        return "ERROR: access outside scratch directory is not allowed"
    if not target.exists():
        return f"ERROR: no such file '{filename}' in scratch"
    return target.read_text(encoding="utf-8")


# ── Tool schemas the model sees ───────────────────────────────────────
TOOLS = [
    {
        "name": "calculator",
        "description": "Evaluate an arithmetic expression. Use for ALL math.",
        "input_schema": {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"],
        },
    },
    {
        "name": "current_time",
        "description": "Get the current local date and time. Takes no input.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_file",
        "description": "Read a text file from the scratch directory, e.g. 'incident_counts.txt'.",
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"],
        },
    },
]

DISPATCH = {
    "calculator": lambda i: tool_calculator(i["expression"]),
    "current_time": lambda i: tool_current_time(),
    "read_file": lambda i: tool_read_file(i["filename"]),
}


def run_agent(client: anthropic.Anthropic, task: str) -> str:
    messages = [{"role": "user", "content": task}]

    for step in range(1, MAX_ITERS + 1):
        resp = client.messages.create(
            model=MODEL, max_tokens=1024, tools=TOOLS, messages=messages
        )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text")

        results = []
        for block in resp.content:
            if block.type == "tool_use":
                print(f"   step {step}: {block.name}({block.input})")
                out = DISPATCH[block.name](block.input)
                print(f"           -> {out!r}")
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": out,
                })
        messages.append({"role": "user", "content": results})

    return "[stopped: hit MAX_ITERS]"


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    print("Hand-built ReAct agent with 3 tools. Example task below; or type your own.\n")
    print("Try: 'Read incident_counts.txt, sum the incidents, and tell me the current time.'\n")

    while True:
        try:
            task = input("task > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if task.lower() in {"quit", "exit", "q"}:
            return
        if not task:
            continue
        print(f"\nclaude > {run_agent(client, task)}\n")


if __name__ == "__main__":
    main()
