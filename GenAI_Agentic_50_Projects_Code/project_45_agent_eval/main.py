"""
Project 45 — Agent evaluation harness (trajectory + outcome).

Evaluate AGENTS, not just answers:
  - trajectory: did it pick the right tools, in a sane order?
  - outcome:    was the final answer correct?

We define a tiny tool-using agent, a gold eval set (expected tools + expected
answer substrings), and a scorer. Run it as a regression suite — wire into CI so
a change that breaks tool selection fails the build.

Run:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py
"""

import ast
import operator
import os
import sys

import anthropic
from dotenv import load_dotenv

MODEL = "claude-opus-5-5"
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def _calc(expr: str):
    def ev(n):
        if isinstance(n, ast.Constant): return n.value
        if isinstance(n, ast.BinOp): return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp): return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported")
    return ev(ast.parse(expr, mode="eval").body)


TOOLS = [
    {"name": "calculator", "description": "Evaluate arithmetic.",
     "input_schema": {"type": "object", "properties": {"expression": {"type": "string"}},
                      "required": ["expression"]}},
    {"name": "to_upper", "description": "Uppercase a string.",
     "input_schema": {"type": "object", "properties": {"text": {"type": "string"}},
                      "required": ["text"]}},
]


def run_agent(client, task: str) -> tuple[str, list[str]]:
    """Return (final_answer, tools_called_in_order)."""
    messages = [{"role": "user", "content": task}]
    trajectory: list[str] = []
    for _ in range(6):
        resp = client.messages.create(model=MODEL, max_tokens=500, tools=TOOLS,
                                       messages=messages)
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text"), trajectory
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                trajectory.append(b.name)
                if b.name == "calculator":
                    try: out = str(_calc(b.input["expression"]))
                    except Exception as e: out = f"ERROR: {e}"
                elif b.name == "to_upper":
                    out = b.input["text"].upper()
                else:
                    out = "ERROR: unknown tool"
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
        messages.append({"role": "user", "content": results})
    return "[no answer]", trajectory


# ── Gold eval set: input, expected tool(s), expected answer substring ──
EVAL = [
    {"task": "What is 25 * 4?", "expect_tools": {"calculator"}, "expect": "100"},
    {"task": "Uppercase the word 'hello'.", "expect_tools": {"to_upper"}, "expect": "HELLO"},
    {"task": "What is (12 + 8) / 5?", "expect_tools": {"calculator"}, "expect": "4"},
    {"task": "What is the capital of France?", "expect_tools": set(), "expect": "Paris"},
]


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")
    client = anthropic.Anthropic()
    print("Agent eval suite (trajectory + outcome)\n")

    passed = 0
    for case in EVAL:
        answer, traj = run_agent(client, case["task"])
        used = set(traj)
        # Trajectory check: the expected tools were used (and no stray tool when none expected)
        traj_ok = case["expect_tools"].issubset(used) and (
            case["expect_tools"] or not used)
        outcome_ok = case["expect"].lower() in answer.lower()
        ok = traj_ok and outcome_ok
        passed += ok
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {case['task']}")
        print(f"        tools={traj} (expected {case['expect_tools'] or 'none'}) "
              f"traj_ok={traj_ok} outcome_ok={outcome_ok}")

    print(f"\n{passed}/{len(EVAL)} cases passed.")
    # Non-zero exit on failure so CI can gate on it.
    sys.exit(0 if passed == len(EVAL) else 1)


if __name__ == "__main__":
    main()
