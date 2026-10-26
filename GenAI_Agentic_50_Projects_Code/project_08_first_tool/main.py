"""
Project 8 — Your first tool call (single tool, MANUAL loop).

The atom of every agent. We give the model ONE tool (a safe calculator) and
handle the tool-use handshake BY HAND:

    model requests the tool  ->  we run it  ->  we return the result  ->  model answers

Doing this manually once is the single best preparation for Tier 2, where
frameworks automate exactly this loop.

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
MAX_ITERS = 5  # guard against runaway loops

# ── The tool definition the model sees ────────────────────────────────
# A strong 'description' is what makes the model call it correctly.
CALCULATOR_TOOL = {
    "name": "calculator",
    "description": (
        "Evaluate a basic arithmetic expression (+, -, *, /, parentheses, "
        "exponent **). Use this for ANY math instead of computing it yourself."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "e.g. '3 * (4 + 5)' or '2 ** 10'",
            }
        },
        "required": ["expression"],
    },
}

# ── Safe evaluator: parse the AST, allow only arithmetic. NEVER eval() ──
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
    ast.Mod: operator.mod,
}


def safe_calc(expression: str) -> float:
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp):
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp):
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError("unsupported expression")
    return ev(ast.parse(expression, mode="eval").body)


def run_tool(name: str, tool_input: dict) -> str:
    """Dispatch a tool call and return its result as a string."""
    if name == "calculator":
        try:
            return str(safe_calc(tool_input["expression"]))
        except Exception as e:  # return the error AS DATA so the model can recover
            return f"ERROR: {e}"
    return f"ERROR: unknown tool '{name}'"


def answer_with_tools(client: anthropic.Anthropic, question: str) -> str:
    """The manual tool-use loop."""
    messages = [{"role": "user", "content": question}]

    for _ in range(MAX_ITERS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            tools=[CALCULATOR_TOOL],
            messages=messages,
        )

        # Always append the assistant turn (it contains any tool_use blocks).
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            # No tool wanted -> this is the final answer.
            return "".join(b.text for b in response.content if b.type == "text")

        # The model requested one or more tools. Run EACH and collect results.
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"   [tool_use] {block.name}({block.input})")
                result = run_tool(block.name, block.input)
                print(f"   [result ] {result}")
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,  # MUST match the tool_use id
                        "content": result,
                    }
                )

        # Return ALL tool results in a single user message, then loop.
        messages.append({"role": "user", "content": tool_results})

    return "[stopped: hit MAX_ITERS without a final answer]"


def main() -> None:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: set ANTHROPIC_API_KEY.")

    client = anthropic.Anthropic()
    print("Calculator agent (manual tool loop). Ask a math question, or 'quit'.")
    print("Try: 'What is 17% of 240, plus 36?'\n")

    while True:
        try:
            q = input("you > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            return
        if q.lower() in {"quit", "exit", "q"}:
            return
        if not q:
            continue
        print(f"\nclaude > {answer_with_tools(client, q)}\n")


if __name__ == "__main__":
    main()
